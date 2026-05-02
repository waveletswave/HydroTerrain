"""Benchmark the three saturation_frequency implementations.

Run::

    python -m benchmarks.bench_saturation_freq

This benchmarks (1) the naive triple-nested-loop, (2) the vectorized
NumPy reference, and (3) the Numba parallel kernel against synthetic
cubes of three sizes:

  - small:  matches your AR basin (T=12, NY=55, NX=72)
  - medium: matches a hypothetical decadal hourly run on AR
            (T=10000, NY=55, NX=72)
  - large:  matches a 10-year hourly run on a 4x-finer grid
            (T=10000, NY=200, NX=300; ~2.4 GB float32 cube)

The point is *not* to claim Numba beats NumPy at any-size — for the
small AR basin it usually doesn't, because Numba pays a JIT-compile
fixed cost and NumPy's vectorized reduction is already very fast at
this size. The point is to **demonstrate that the toolkit's HPC kernel
becomes useful as the workload grows**, which is the real scaling story
for going from 4 scenarios → 200 burn × LAI × depth combos in the
manuscript phase.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np


def _make_cube(t: int, ny: int, nx: int, seed: int = 0) -> np.ndarray:
    """Synthetic water-table-depth cube with realistic-ish saturation pattern.

    Generates float32 directly (rather than float64 -> float32 cast)
    so peak memory stays at ~1x the cube size.
    """
    rng = np.random.default_rng(seed)
    # baseline depth ~ 2 m, with noise; float32 throughout
    base = rng.standard_normal((t, ny, nx), dtype=np.float32)
    base *= 0.5
    base += 2.0
    # randomly punch zeros (saturated cells) into ~10% of the cube.
    # Generate the random field in float32 to avoid a float64 intermediate.
    sat_mask = rng.random((t, ny, nx), dtype=np.float32) < 0.10
    base[sat_mask] = 0.0
    return base


def _time_call(fn, *args, repeats: int = 3, warmup: int = 1, **kwargs) -> float:
    """Return the best-of-N wall-clock time in milliseconds."""
    for _ in range(warmup):
        fn(*args, **kwargs)
    best = float("inf")
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn(*args, **kwargs)
        elapsed = (time.perf_counter() - t0) * 1000.0
        best = min(best, elapsed)
    return best


def main() -> int:
    # Import here so module is loadable even if hydroterrain isn't installed yet
    from hydroterrain.spatial.saturation_freq import (
        compute_saturation_frequency_pure_numpy,
        compute_saturation_frequency_loop_python,
        compute_saturation_frequency_numba,
        numba_available,
    )

    sizes = {
        "small  (T=12, AR-grid)":      (12, 55, 72),
        "medium (T=10000, AR-grid)":   (10000, 55, 72),
        "large  (T=5000, 4x AR-grid)": (5000, 200, 300),
    }

    # Conservative RAM ceiling: skip a workload if its cube alone exceeds 1 GB
    # (peak memory during the reduction is ~3x the cube, and we want headroom).
    MEM_CEIL_GB = 4.0

    print("=" * 70)
    print("Saturation-frequency kernel benchmark")
    print(f"  Numba available: {numba_available()}")
    print(f"  Memory ceiling per cube: {MEM_CEIL_GB} GB")
    print("=" * 70)
    print()

    results = []
    for label, (t, ny, nx) in sizes.items():
        cube_gb = (t * ny * nx * 4) / 1e9   # float32
        if cube_gb > MEM_CEIL_GB:
            print(f"--- {label}: SKIPPED (cube={cube_gb:.2f} GB > "
                  f"ceiling {MEM_CEIL_GB} GB) ---")
            print(f"  (raise MEM_CEIL_GB if your machine has more RAM)\n")
            continue

        try:
            cube = _make_cube(t, ny, nx)
        except (MemoryError, np.core._exceptions._ArrayMemoryError) as e:  # type: ignore[attr-defined]
            print(f"--- {label}: SKIPPED (alloc failed: {e}) ---\n")
            continue
        print(f"--- {label}  shape={cube.shape}  size={cube.nbytes/1e6:.1f} MB ---")

        out_np = compute_saturation_frequency_pure_numpy(cube, threshold=0.05)

        # Pure NumPy
        t_np = _time_call(compute_saturation_frequency_pure_numpy,
                          cube, threshold=0.05, repeats=3, warmup=1)
        print(f"  numpy   : {t_np:9.2f} ms")

        # Naive loop — skip on the large size (would take minutes)
        t_loop = None
        if t * ny * nx <= 50_000_000:
            t_loop = _time_call(compute_saturation_frequency_loop_python,
                                cube, threshold=0.05, repeats=1, warmup=0)
            out_loop = compute_saturation_frequency_loop_python(cube, threshold=0.05)
            np.testing.assert_allclose(out_np, out_loop, atol=1e-6)
            print(f"  loop    : {t_loop:9.2f} ms   "
                  f"(slowdown vs numpy: {t_loop/t_np:.1f}x)")
        else:
            print(f"  loop    : skipped (would take several minutes)")

        # Numba (if available)
        t_nb = None
        if numba_available():
            t_nb = _time_call(compute_saturation_frequency_numba,
                              cube, threshold=0.05, repeats=3, warmup=2)
            out_nb = compute_saturation_frequency_numba(cube, threshold=0.05)
            np.testing.assert_allclose(out_np, out_nb, atol=1e-6)
            speedup = t_np / t_nb if t_nb > 0 else 0
            print(f"  numba   : {t_nb:9.2f} ms   "
                  f"(speedup vs numpy: {speedup:.2f}x)")
        else:
            print(f"  numba   : not available")

        results.append({
            "size": label,
            "shape": [t, ny, nx],
            "time_ms": {"numpy": t_np, "loop": t_loop, "numba": t_nb},
        })
        print()

    # Save results JSON for the report
    out_dir = Path(__file__).resolve().parent
    out_path = out_dir / "results.json"
    out_path.write_text(json.dumps(results, indent=2))
    print(f"Results written to: {out_path}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
