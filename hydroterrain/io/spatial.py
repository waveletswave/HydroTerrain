"""Reader for DHSVM spatial map outputs (binary format).

Currently supports water-table-depth maps (``Map.Soil.TableDepth.bin``).
Other variables can be added by following the same pattern.

File format
-----------
DHSVM writes spatial maps as a stream of float32 values (little-endian
on the platforms we target), in row-major order. Multiple timesteps
configured in the ``MAP DUMPS`` section of the .dhs file are concatenated
into a single binary file in chronological order.

The file size is therefore:
    file_size = N_timesteps * NY * NX * 4 bytes
"""
from __future__ import annotations

from pathlib import Path

import numpy as np


class TableDepthMapReader:
    """Reader for ``<prefix>Map.Soil.TableDepth.bin``.

    Parameters
    ----------
    path : Path or str
        Path to the binary file.
    ny, nx : int
        Grid dimensions (rows, cols). Must match the basin's grid;
        the ``Scenario`` dataclass stores these.
    """

    DTYPE = np.float32     # DHSVM map binaries are float32
    BYTES_PER_VALUE = 4    # sizeof(float32)

    def __init__(self, path: Path | str, ny: int, nx: int):
        self.path = Path(path)
        self.ny = int(ny)
        self.nx = int(nx)

    def n_timesteps(self) -> int:
        """Infer the number of timesteps stored in this file from its size."""
        if not self.path.exists():
            raise FileNotFoundError(f"Map binary not found: {self.path}")
        size = self.path.stat().st_size
        per_timestep = self.ny * self.nx * self.BYTES_PER_VALUE
        if size % per_timestep != 0:
            raise ValueError(
                f"File size {size} bytes is not a multiple of "
                f"NY*NX*4 = {per_timestep} for grid {self.ny}x{self.nx}. "
                f"Possible grid mismatch."
            )
        return size // per_timestep

    def load(self) -> np.ndarray:
        """Load the entire file as a (T, NY, NX) array.

        Returns
        -------
        np.ndarray, shape (T, NY, NX), dtype float32
            T is auto-detected from file size. Values are water-table
            depth in meters (DHSVM convention: positive downward).
            Cells outside the basin mask are 0.0 (DHSVM-internal sentinel).
        """
        n_t = self.n_timesteps()
        raw = np.fromfile(self.path, dtype=self.DTYPE)
        return raw.reshape(n_t, self.ny, self.nx)

    def load_timestep(self, t: int) -> np.ndarray:
        """Load a single timestep without reading the whole file.

        Parameters
        ----------
        t : int
            Zero-based timestep index.

        Returns
        -------
        np.ndarray, shape (NY, NX), dtype float32
        """
        n_t = self.n_timesteps()
        if not (0 <= t < n_t):
            raise IndexError(f"Timestep {t} out of range [0, {n_t})")
        per_step = self.ny * self.nx
        offset = t * per_step * self.BYTES_PER_VALUE
        with self.path.open("rb") as f:
            f.seek(offset)
            buf = f.read(per_step * self.BYTES_PER_VALUE)
        return np.frombuffer(buf, dtype=self.DTYPE).reshape(self.ny, self.nx)

    def active_mask(self, sentinel: float = 0.0) -> np.ndarray:
        """Return a boolean (NY, NX) mask of cells inside the basin.

        Active cells have nonzero water-table depth in at least one
        loaded timestep. Outside-basin cells stay at the sentinel value
        (default 0.0) at every timestep.

        Returns
        -------
        np.ndarray, shape (NY, NX), dtype bool
            True where the cell is part of the active basin.
        """
        cube = self.load()
        return np.any(cube != sentinel, axis=0)
