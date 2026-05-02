"""Spatial diagnostics and HPC kernels."""
from hydroterrain.spatial.saturation_freq import (
    compute_saturation_frequency,
    compute_saturation_frequency_pure_numpy,
    compute_saturation_frequency_loop_python,
    compute_saturation_frequency_numba,
    numba_available,
)

__all__ = [
    "compute_saturation_frequency",
    "compute_saturation_frequency_pure_numpy",
    "compute_saturation_frequency_loop_python",
    "compute_saturation_frequency_numba",
    "numba_available",
]
