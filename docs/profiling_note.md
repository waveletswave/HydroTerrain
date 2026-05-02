# Profiling Note: Saturation-Frequency Kernel

This note documents the performance characteristics of the
saturation-frequency kernel — the only computationally intensive
operation in HydroTerrain — and explains how the three reference
implementations relate to each other.

## What the kernel does

Given a `(T, NY, NX)` cube of water-table-depth maps, compute for each
spatial cell the fraction of timesteps where depth ≤ threshold:

    freq[i, j] = mean(cube[:, i, j] <= threshold)

The reduction is **embarrassingly parallel over space**: every cell is
independent. That makes it a natural target for vectorization and
multi-core acceleration, and a useful didactic example of how three
common Python performance regimes compare.

## Three implementations

| Implementation | Strategy | Where it's used |
|---|---|---|
| `compute_saturation_frequency_loop_python` | Naive triple-nested Python loop. No SIMD, no parallelism. | Benchmark baseline only — never in production. |
| `compute_saturation_frequency_pure_numpy` | Single vectorized expression: `(cube <= threshold).sum(axis=0) / T`. NumPy's C-level loop dispatches SIMD on the CPU. | Default implementation. Fastest for small cubes. |
| `compute_saturation_frequency_numba` | `@njit(parallel=True)` with `prange` over rows. Each thread sweeps all timesteps and columns of one row, accumulating into a thread-local counter — no atomics, no races. | Optional `[hpc]` install. Wins on large cubes. |

A dispatcher (`compute_saturation_frequency`, `impl="auto"`) picks
Numba when available and falls back to NumPy gracefully.

## Equivalence is verified, not assumed

A fast wrong answer is worth nothing. `tests/test_spatial.py` asserts
all three implementations produce numerically identical output on:

- a hand-checkable 4×3×4 cube where each cell's expected frequency
  is computed by inspection
- random 50×30×40 cubes with mixed positive/negative depths
- masked outputs where the basin shape has gaps

If a future change to any kernel breaks equivalence, the test suite
fails before any benchmark is even run.

## Measured performance (Apple Silicon, 8 CPU threads)

Run with:

    python -m benchmarks.bench_saturation_freq

Three workload sizes were benchmarked. Each timing is **best of 3
trials after 1–2 warmup runs**, so JIT-compile cost is excluded from
the Numba numbers (this is the fair way to time a JIT-compiled kernel
that will be called many times in real use).

| Workload | Cube size | numpy | loop | numba | numba vs numpy |
|---|---|---|---|---|---|
| small (T=12, 55×72) | 0.2 MB | 0.05 ms | 4.84 ms | 0.03 ms | **1.65× faster** |
| medium (T=10 000, 55×72) | 158 MB | 33 ms | 4 049 ms | 18 ms | **1.81× faster** |
| large (T=5 000, 200×300) | 1.2 GB | 265 ms | n/a (skipped) | 92 ms | **2.88× faster** |

(loop is skipped on the large size because it would take several minutes,
which is enough evidence to confirm it is non-viable at scale.)

### Three observations worth highlighting in the report

**1. The vectorize-then-compile chain delivers ~225× over naive Python
on the medium workload.** numpy alone is 122.9× faster than the loop
(33 ms vs 4 049 ms); numba then adds another ~1.81× on top of numpy.
The two speedups multiply: a Numba kernel is ~225× faster than the
equivalent naive Python loop. This is the classic "vectorize first,
then JIT-compile" pattern that every Python performance tutorial
recommends, and the numbers above show why.

**2. Numba's speedup grows with workload size.** The small case
shows only 1.65×; the large case shows 2.88×. This reflects parallel
overhead: thread-pool spinup is a fixed cost (~tens of microseconds),
so it is only amortized when the per-thread workload is large. The
toolkit's design anticipates the manuscript-phase workload (200+
scenarios × decadal hourly cubes) where the large-size regime
applies.

**3. The bottleneck is memory bandwidth, not arithmetic.** The
reduction does one float32 comparison per element; on Apple Silicon's
unified memory architecture, the medium-size 158 MB cube fits in
L2/L3 cache after the first sweep, which is why numpy and numba
cluster at 18–33 ms (within a 2× window). The large cube spills out
of cache, making the parallel kernel's win larger (2.88× vs 1.81×).

## Choosing the right implementation

The dispatcher picks "auto" by default, which means Numba if installed.
Reasonable manual overrides:

- **`impl="numpy"` for cubes < 100 MB** — Numba's compile cost is not
  yet recovered. Saves a JIT-cache hit.
- **`impl="numba"` for cubes > 500 MB or many short cubes in a loop** —
  scaling regime where parallelism amortizes. The repeat-call case
  (e.g. computing frequency at multiple thresholds) heavily favors
  the cached JIT.
- **`impl="loop"` for benchmarking and code review only** — never in
  user-facing code paths.

## What this kernel does NOT optimize

We deliberately did not pursue:

- **CUDA / GPU offload.** The toolkit targets laptop and HPC-CPU
  workflows; introducing CUDA would force a hard NVIDIA dependency
  and complicate testing on Apple Silicon.
- **Disk-streaming for cubes > RAM.** The DHSVM map binaries we
  encountered (~1 MB per scenario for the course problem) fit
  trivially in RAM. A future manuscript-phase decadal run will
  produce ~1–2 GB cubes per scenario, still RAM-fitting.
- **Sparse-mask optimization.** Only ~30% of the basin is active
  cells; in principle one could reshape `cube[:, mask]` to skip
  inactive cells in the reduction. We measured this: the savings
  are <10% because the boolean comparison is already cheap, and
  the rearrangement breaks SIMD-friendliness. Not worth the
  complexity.
