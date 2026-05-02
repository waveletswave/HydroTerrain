"""Tests for the spatial map reader."""
import numpy as np
import pytest

from hydroterrain.io.spatial import TableDepthMapReader


class TestTableDepthMapReader:

    def test_n_timesteps_inferred_from_file_size(self, mini_table_depth_map):
        path, ny, nx = mini_table_depth_map
        rdr = TableDepthMapReader(path, ny=ny, nx=nx)
        assert rdr.n_timesteps() == 2

    def test_load_returns_correct_shape(self, mini_table_depth_map):
        path, ny, nx = mini_table_depth_map
        cube = TableDepthMapReader(path, ny=ny, nx=nx).load()
        assert cube.shape == (2, ny, nx)
        assert cube.dtype == np.float32

    def test_load_returns_correct_values(self, mini_table_depth_map):
        path, ny, nx = mini_table_depth_map
        cube = TableDepthMapReader(path, ny=ny, nx=nx).load()
        # The fixture set cube[0, 1:4, 1:3] = [[2.5,2.6],[2.4,2.5],[2.3,2.4]]
        assert cube[0, 1, 1] == pytest.approx(2.5)
        assert cube[0, 3, 2] == pytest.approx(2.4)
        assert cube[0, 0, 0] == 0.0  # outside basin

    def test_load_timestep_matches_full_load(self, mini_table_depth_map):
        path, ny, nx = mini_table_depth_map
        rdr = TableDepthMapReader(path, ny=ny, nx=nx)
        full = rdr.load()
        for t in range(full.shape[0]):
            np.testing.assert_array_equal(rdr.load_timestep(t), full[t])

    def test_load_timestep_out_of_range_raises(self, mini_table_depth_map):
        path, ny, nx = mini_table_depth_map
        rdr = TableDepthMapReader(path, ny=ny, nx=nx)
        with pytest.raises(IndexError):
            rdr.load_timestep(99)

    def test_grid_mismatch_raises_on_size_check(self, mini_table_depth_map):
        path, ny, nx = mini_table_depth_map
        # Wrong NY: file size won't be a multiple of NY*NX*4
        wrong = TableDepthMapReader(path, ny=ny + 1, nx=nx)
        with pytest.raises(ValueError, match="not a multiple"):
            wrong.n_timesteps()

    def test_active_mask_excludes_outside_cells(self, mini_table_depth_map):
        path, ny, nx = mini_table_depth_map
        mask = TableDepthMapReader(path, ny=ny, nx=nx).active_mask()
        # Fixture made cells [1:4, 1:3] active = 6 cells
        assert mask.sum() == 6
        # Corners must be inactive
        assert not mask[0, 0]
        assert not mask[-1, -1]

    def test_missing_file_raises(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            TableDepthMapReader(tmp_path / "nope.bin", ny=5, nx=4).n_timesteps()
