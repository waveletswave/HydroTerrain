"""Per-cell saturation frequency from a stack of water-table-depth maps.

Given a (T, NY, NX) cube of water-table depths, "saturation frequency"
at cell (i, j) is the fraction of timesteps where ``z[t, i, j] <= eps``,
i.e. how often that cell sat at or above the surface during the
sampled period.

This is the spatial-VSA fingerprint we need:

  - Uniform-depth simulations should produce parameter-driven, geometrically
    smooth saturation patterns.
  - Variable-depth (terrain-coevolved) simulations should produce
    saturation patterns that hug the topography — concentrated in
    high-TWI valley convergences and absent on dry ridges.

HPC narrative
-------------
The reduction is *embarrassingly parallel* over space (each cell is
independent). For one basin the cube is small (~24 MB for AR), but the
toolkit is designed to scale to:

  - many scenarios (4, then 50, then 200 burn × LAI × depth combos)
  - longer simulations (decades) — cube grows linearly with T
  - finer grids (10m DHSVM) — NY*NX scales quadratically

We provide three implementations that share a verified-equivalent
output (see tests):

  1. ``compute_saturation_frequency_pure_numpy`` — readable reference
     implementation using NumPy broadcasting. The fastest pure-numpy
     option for the data sizes here.
  2. ``compute_saturation_frequency_loop_python`` — explicit nested
     loop, deliberately slow. Used only as a profiling baseline so
     speedup numbers in the report are honest (vectorized vs naive).
  3. ``compute_saturation_frequency_numba`` — ``@njit(parallel=True)``
     with ``prange`` over rows. Activates when ``numba`` is installed.
     Provides the speedup story for the HPC section.

The public ``compute_saturation_frequency`` dispatcher selects an
implementation by name, with a fallback to NumPy if Numba is absent.
"""
from __future__ import annotations

from typing import Literal

import numpy as np


# --------------------------------------------------------------------- #
# Implementation 1: pure NumPy (vectorized reference)
# --------------------------------------------------------------------- #
def compute_saturation_frequency_pure_numpy(
    cube: np.ndarray,
    threshold: float = 0.0,
    active_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Vectorized NumPy reference implementation.

    Parameters
    ----------
    cube : np.ndarray
        Shape (T, NY, NX), dtype float32 or float64. Water-table depth
        in meters; positive values mean WT is below surface, ``<=0``
        means the cell is saturated/exfiltrating at that timestep.
    threshold : float, optional
        Saturation threshold. Default 0.0 (Wigmosta et al. 1994 convention).
        Setting ``threshold=0.05`` gives "near-saturated" frequency.
    active_mask : np.ndarray, optional
        Boolean (NY, NX) basin mask. Cells with ``mask == False`` are
        set to ``np.nan`` in the output. If None, all cells are kept.

    Returns
    -------
    np.ndarray, shape (NY, NX), float32
        Saturation frequency in [0, 1]. NaN outside the active mask.
    """
    if cube.ndim != 3:
        raise ValueError(f"cube must be 3D (T,NY,NX); got shape {cube.shape}")

    n_t = cube.shape[0]
    if n_t == 0:
        raise ValueError("cube has zero timesteps")

    # Sum over time axis; divide by N to get frequency.
    freq = (cube <= threshold).sum(axis=0).astype(np.float32) / float(n_t)

    if active_mask is not None:
        if active_mask.shape != cube.shape[1:]:
            raise ValueError(
                f"active_mask shape {active_mask.shape} does not match "
                f"cube spatial shape {cube.shape[1:]}"
            )
        freq = np.where(active_mask, freq, np.nan).astype(np.float32)
    return freq


# --------------------------------------------------------------------- #
# Implementation 2: explicit Python loop (deliberately slow baseline)
# --------------------------------------------------------------------- #
def compute_saturation_frequency_loop_python(
    cube: np.ndarray,
    threshold: float = 0.0,
    active_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Naive triple-nested-loop implementation.

    Used **only** as a baseline so the profiling report can show an
    honest order-of-magnitude speedup from vectorization. Not for
    production use.
    """
    if cube.ndim != 3:
        raise ValueError(f"cube must be 3D (T,NY,NX); got shape {cube.shape}")
    n_t, ny, nx = cube.shape
    if n_t == 0:
        raise ValueError("cube has zero timesteps")

    out = np.zeros((ny, nx), dtype=np.float32)
    for i in range(ny):
        for j in range(nx):
            count = 0
            for t in range(n_t):
                if cube[t, i, j] <= threshold:
                    count += 1
            out[i, j] = count / float(n_t)

    if active_mask is not None:
        out = np.where(active_mask, out, np.nan).astype(np.float32)
    return out


# --------------------------------------------------------------------- #
# Implementation 3: Numba @njit parallel (HPC story)
#
# We import Numba lazily inside a try/except so the package remains
# installable and usable on systems where Numba is not yet available;
# the dispatcher falls back gracefully.
# --------------------------------------------------------------------- #
_NUMBA_AVAILABLE: bool
try:
    from numba import njit, prange  # type: ignore[import-not-found]

    @njit(parallel=True, cache=True, fastmath=False)
    def _saturation_frequency_numba_kernel(
        cube: np.ndarray, threshold: float
    ) -> np.ndarray:
        """Numba-compiled, row-parallel saturation frequency reduction.

        Parallelism: rows (axis 1). Each thread sweeps all timesteps and
        all columns for one row, accumulating into a thread-local counter.
        No cross-thread writes -> no races, no atomics needed.
        """
        n_t, ny, nx = cube.shape
        out = np.zeros((ny, nx), dtype=np.float32)
        inv_t = 1.0 / float(n_t)
        # prange tells Numba to parallelize this loop
        for i in prange(ny):
            for j in range(nx):
                count = 0
                for t in range(n_t):
                    if cube[t, i, j] <= threshold:
                        count += 1
                out[i, j] = count * inv_t
        return out

    _NUMBA_AVAILABLE = True

except Exception:  # numba missing or failed to compile
    _NUMBA_AVAILABLE = False


def compute_saturation_frequency_numba(
    cube: np.ndarray,
    threshold: float = 0.0,
    active_mask: np.ndarray | None = None,
) -> np.ndarray:
    """Numba @njit(parallel=True) implementation.

    Raises
    ------
    RuntimeError
        If Numba is not installed or failed to import.
    """
    if not _NUMBA_AVAILABLE:
        raise RuntimeError(
            "Numba is not available. Either install numba (`pip install numba`) "
            "or use compute_saturation_frequency_pure_numpy."
        )
    if cube.ndim != 3:
        raise ValueError(f"cube must be 3D (T,NY,NX); got shape {cube.shape}")
    if cube.shape[0] == 0:
        raise ValueError("cube has zero timesteps")

    # Numba prefers contiguous arrays of a known dtype
    cube_c = np.ascontiguousarray(cube, dtype=np.float32)
    out = _saturation_frequency_numba_kernel(cube_c, float(threshold))

    if active_mask is not None:
        if active_mask.shape != cube.shape[1:]:
            raise ValueError(
                f"active_mask shape {active_mask.shape} does not match "
                f"cube spatial shape {cube.shape[1:]}"
            )
        out = np.where(active_mask, out, np.nan).astype(np.float32)
    return out


# --------------------------------------------------------------------- #
# Public dispatcher
# --------------------------------------------------------------------- #
ImplName = Literal["numpy", "loop", "numba", "auto"]


def compute_saturation_frequency(
    cube: np.ndarray,
    threshold: float = 0.0,
    active_mask: np.ndarray | None = None,
    impl: ImplName = "auto",
) -> np.ndarray:
    """Dispatch to one of the three implementations.

    Parameters
    ----------
    cube : np.ndarray, shape (T, NY, NX)
    threshold : float
    active_mask : np.ndarray or None
    impl : {"auto", "numpy", "loop", "numba"}
        ``"auto"`` picks Numba if available, else NumPy. ``"loop"`` is
        only useful for benchmarking.

    Returns
    -------
    np.ndarray, shape (NY, NX), float32
    """
    if impl == "auto":
        impl = "numba" if _NUMBA_AVAILABLE else "numpy"

    if impl == "numpy":
        return compute_saturation_frequency_pure_numpy(cube, threshold, active_mask)
    if impl == "loop":
        return compute_saturation_frequency_loop_python(cube, threshold, active_mask)
    if impl == "numba":
        return compute_saturation_frequency_numba(cube, threshold, active_mask)
    raise ValueError(f"Unknown impl '{impl}'. "
                     "Valid: 'auto', 'numpy', 'loop', 'numba'.")


def numba_available() -> bool:
    """True iff Numba imported successfully at module load time."""
    return _NUMBA_AVAILABLE
