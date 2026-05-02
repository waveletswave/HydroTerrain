"""Shared pytest fixtures.

These fixtures generate tiny synthetic DHSVM output files in a tmp_path
so tests are fully self-contained — no dependency on real run outputs.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest


# ---------------------------------------------------------------------
# Synthetic Aggregated.Values (3 timesteps, just the columns we exercise)
# ---------------------------------------------------------------------
@pytest.fixture
def mini_aggregated(tmp_path: Path) -> Path:
    """Write a 3-row Aggregated.Values-like file and return its path."""
    text = (
        "Date Precip(m) TotalET IExcess(m)\n"
        "01/01/2016-00:00:00 0.000 0.0 0.0\n"
        "01/01/2016-01:00:00 0.005 0.001 0.000\n"
        "01/01/2016-02:00:00 0.010 0.002 0.001\n"
    )
    p = tmp_path / "MINIAggregated.Values"
    p.write_text(text)
    return p


# ---------------------------------------------------------------------
# Synthetic saturation_extent.txt
# ---------------------------------------------------------------------
@pytest.fixture
def mini_saturation_extent(tmp_path: Path) -> Path:
    """Write a 3-row saturation_extent file and return its path."""
    text = (
        "01.01.2016-00:00:00 0.0000\n"
        "01.01.2016-01:00:00 5.1234\n"
        "01.01.2016-02:00:00 12.987\n"
    )
    p = tmp_path / "MINIsaturation_extent.txt"
    p.write_text(text)
    return p


# ---------------------------------------------------------------------
# Synthetic Stream.Flow (8 fields per line, last is "Totals")
# ---------------------------------------------------------------------
@pytest.fixture
def mini_streamflow(tmp_path: Path) -> Path:
    """Write a 3-row Stream.Flow file and return its path."""
    text = (
        '01.01.2016-00:00:00          0            0            0            0            0            0 "Totals"\n'
        '01.01.2016-01:00:00          0            0            0       6.7034      -2.7705      -2.7705 "Totals"\n'
        '01.01.2016-02:00:00          0            0            0       6.6284    -0.074964    -0.074964 "Totals"\n'
    )
    p = tmp_path / "MINIStream.Flow"
    p.write_text(text)
    return p


# ---------------------------------------------------------------------
# Synthetic Map.Soil.TableDepth.bin: 2 timesteps, 5x4 grid, with a basin mask
# ---------------------------------------------------------------------
@pytest.fixture
def mini_table_depth_map(tmp_path: Path) -> tuple[Path, int, int]:
    """Write a tiny 2x5x4 water-table-depth binary and return path + dims."""
    ny, nx = 5, 4
    cube = np.zeros((2, ny, nx), dtype=np.float32)
    # Make a 3x2 active interior region with realistic depths
    cube[0, 1:4, 1:3] = np.array([
        [2.5, 2.6],
        [2.4, 2.5],
        [2.3, 2.4],
    ], dtype=np.float32)
    cube[1, 1:4, 1:3] = cube[0, 1:4, 1:3] - 0.05  # shallower in next timestep

    p = tmp_path / "MINIMap.Soil.TableDepth.bin"
    cube.tofile(p)
    return p, ny, nx


# ---------------------------------------------------------------------
# Synthetic scenarios.yaml + the four mini-files arranged as DHSVM would
# ---------------------------------------------------------------------
@pytest.fixture
def mini_project(tmp_path: Path) -> Path:
    """Build a fake project tree with 1 scenario, all 4 file kinds present.

    Returns
    -------
    Path
        Path to the synthetic ``scenarios.yaml`` file.
    """
    project = tmp_path / "fake_project"
    out = project / "runs" / "TEST"
    out.mkdir(parents=True)

    prefix = "TST_S"

    # 4 mini files — must use the SAME prefix as scenarios.yaml below
    (out / f"{prefix}Aggregated.Values").write_text(
        "Date Precip(m) TotalET IExcess(m)\n"
        "01/01/2016-00:00:00 0.000 0.0 0.0\n"
        "01/01/2016-01:00:00 0.005 0.001 0.000\n"
    )
    (out / f"{prefix}saturation_extent.txt").write_text(
        "01.01.2016-00:00:00 0.0000\n"
        "01.01.2016-01:00:00 5.1234\n"
    )
    (out / f"{prefix}Stream.Flow").write_text(
        '01.01.2016-00:00:00 0 0 0 0 0 0 "Totals"\n'
        '01.01.2016-01:00:00 0 0 0 6.7 -2.7 -2.7 "Totals"\n'
    )
    ny, nx = 5, 4
    cube = np.zeros((2, ny, nx), dtype=np.float32)
    cube[0, 1:4, 1:3] = 2.5
    cube[1, 1:4, 1:3] = 2.4
    cube.tofile(out / f"{prefix}Map.Soil.TableDepth.bin")

    yaml_text = f"""
project_root: {project}

scenarios:
  TEST:
    basin: TST
    depth: variable
    output_dir: runs/TEST
    prefix: {prefix}
    grid:
      ny: {ny}
      nx: {nx}
"""
    yaml_path = project / "scenarios.yaml"
    yaml_path.write_text(yaml_text)
    return yaml_path
