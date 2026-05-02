"""Reader for DHSVM soil-depth input binary files.

These are the per-cell maximum soil depths used as model input — distinct
from the dynamic ``Map.Soil.TableDepth.bin`` outputs in two ways:

1. Sentinel value is ``-9999.0`` (DHSVM input convention), not ``0.0``.
2. They are 2D snapshots, not (T, NY, NX) cubes — one map per file.

Two flavors are typical:
  - ``soildepth.bin``                    — variable, terrain-coevolved
  - ``soildepth_uniform_<X>m.bin``       — uniform thickness X (e.g. 2.0)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np


class SoilDepthReader:
    """Reader for DHSVM soil-depth input binaries.

    Parameters
    ----------
    path : Path or str
        Path to the binary file (e.g. ``soildepth.bin``).
    ny, nx : int
        Grid dimensions (rows, cols).
    sentinel : float, optional
        Cell value used to mark "outside basin". Default ``-9999.0``,
        which matches the convention in this project's input files.
    """

    DTYPE = np.float32
    BYTES_PER_VALUE = 4

    def __init__(self, path: Path | str, ny: int, nx: int,
                 sentinel: float = -9999.0):
        self.path = Path(path)
        self.ny = int(ny)
        self.nx = int(nx)
        self.sentinel = float(sentinel)

    def load(self) -> np.ndarray:
        """Load the soil-depth map as an (NY, NX) array.

        Returns
        -------
        np.ndarray, shape (NY, NX), float32
            Soil depth in meters; cells outside the basin are at
            ``self.sentinel`` (typically -9999).
        """
        if not self.path.exists():
            raise FileNotFoundError(f"Soil depth file not found: {self.path}")
        size = self.path.stat().st_size
        expected = self.ny * self.nx * self.BYTES_PER_VALUE
        if size != expected:
            raise ValueError(
                f"File size {size} bytes != expected NY*NX*4 = {expected} "
                f"for grid {self.ny}x{self.nx}."
            )
        return np.fromfile(self.path, dtype=self.DTYPE).reshape(self.ny, self.nx)

    def load_masked(self) -> np.ndarray:
        """Same as ``load()`` but with sentinel cells set to NaN.

        Convenient for plotting and statistics: ``np.nanmean`` etc. just work.
        """
        arr = self.load()
        return np.where(arr == self.sentinel, np.nan, arr).astype(np.float32)

    def active_mask(self) -> np.ndarray:
        """Return boolean (NY, NX) mask: True where the cell is inside the basin."""
        return self.load() != self.sentinel
