"""Tests for the soil-depth reader and figure."""
import numpy as np
import pytest

from hydroterrain.io.soildepth import SoilDepthReader


@pytest.fixture
def synth_soildepth_files(tmp_path):
    """Build two synthetic soildepth.bin files (uniform and variable)."""
    ny, nx = 5, 4
    # Uniform: 2.0 inside, sentinel outside
    uniform = np.full((ny, nx), -9999.0, dtype=np.float32)
    uniform[1:4, 1:3] = 2.0
    p_unif = tmp_path / "soildepth_uniform_2.0m.bin"
    uniform.tofile(p_unif)

    # Variable: same active mask, different values
    variable = np.full((ny, nx), -9999.0, dtype=np.float32)
    variable[1:4, 1:3] = np.array([
        [3.5, 2.8],
        [2.0, 1.5],
        [4.5, 3.2],
    ], dtype=np.float32)
    p_var = tmp_path / "soildepth.bin"
    variable.tofile(p_var)

    return p_unif, p_var, ny, nx


class TestSoilDepthReader:

    def test_load_returns_correct_shape(self, synth_soildepth_files):
        p_unif, _, ny, nx = synth_soildepth_files
        rdr = SoilDepthReader(p_unif, ny=ny, nx=nx)
        arr = rdr.load()
        assert arr.shape == (ny, nx)
        assert arr.dtype == np.float32

    def test_load_sentinel_preserved(self, synth_soildepth_files):
        p_unif, _, ny, nx = synth_soildepth_files
        arr = SoilDepthReader(p_unif, ny=ny, nx=nx).load()
        assert arr[0, 0] == -9999.0
        assert arr[-1, -1] == -9999.0

    def test_load_active_values(self, synth_soildepth_files):
        _, p_var, ny, nx = synth_soildepth_files
        arr = SoilDepthReader(p_var, ny=ny, nx=nx).load()
        assert arr[1, 1] == pytest.approx(3.5)
        assert arr[3, 2] == pytest.approx(3.2)

    def test_load_masked_replaces_sentinel_with_nan(self, synth_soildepth_files):
        p_unif, _, ny, nx = synth_soildepth_files
        arr = SoilDepthReader(p_unif, ny=ny, nx=nx).load_masked()
        assert np.isnan(arr[0, 0])      # sentinel cell
        assert arr[1, 1] == pytest.approx(2.0)   # active cell

    def test_active_mask_correct(self, synth_soildepth_files):
        p_unif, _, ny, nx = synth_soildepth_files
        mask = SoilDepthReader(p_unif, ny=ny, nx=nx).active_mask()
        assert mask.dtype == bool
        # 6 active cells in fixture
        assert mask.sum() == 6
        assert mask[1, 1]
        assert not mask[0, 0]

    def test_size_mismatch_raises(self, synth_soildepth_files):
        p_unif, _, ny, nx = synth_soildepth_files
        # Wrong NY: file size won't match
        wrong = SoilDepthReader(p_unif, ny=ny + 1, nx=nx)
        with pytest.raises(ValueError, match="File size"):
            wrong.load()

    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            SoilDepthReader(tmp_path / "nope.bin", ny=5, nx=4).load()

    def test_custom_sentinel(self, tmp_path):
        ny, nx = 3, 3
        arr = np.full((ny, nx), 999.0, dtype=np.float32)
        arr[1, 1] = 2.0
        p = tmp_path / "depth.bin"
        arr.tofile(p)

        rdr = SoilDepthReader(p, ny=ny, nx=nx, sentinel=999.0)
        masked = rdr.load_masked()
        assert np.isnan(masked[0, 0])
        assert masked[1, 1] == pytest.approx(2.0)


class TestSoilDepthFigure:
    """Smoke test the figure generation end-to-end."""

    def test_figure_generation(self, synth_soildepth_files, tmp_path):
        from hydroterrain.figures.soildepth_map import (
            make_soildepth_comparison_figure,
        )
        p_unif, p_var, ny, nx = synth_soildepth_files
        out = tmp_path / "soildepth_test.png"
        result = make_soildepth_comparison_figure(
            path_uniform=p_unif,
            path_variable=p_var,
            ny=ny, nx=nx,
            out_path=out,
            basin_label="TEST",
        )
        assert result == out
        assert out.exists()
        assert out.stat().st_size > 1000   # PNG should be at least 1 KB
