"""Tests for the spatial saturation_frequency kernels.

Critical guarantee tested here: all three implementations
(loop, numpy, numba) MUST produce identical output. This is what makes
the HPC speedup honest — a fast wrong answer is worth nothing.
"""
import numpy as np
import pytest

from hydroterrain.spatial.saturation_freq import (
    compute_saturation_frequency,
    compute_saturation_frequency_loop_python,
    compute_saturation_frequency_pure_numpy,
    compute_saturation_frequency_numba,
    numba_available,
)


@pytest.fixture
def small_cube():
    """Tiny deterministic cube. Hand-checkable saturation frequencies."""
    # 4 timesteps, 3x4 grid
    cube = np.zeros((4, 3, 4), dtype=np.float32)
    # cell (0, 0): saturated at t=0,1,2 -> freq = 3/4 = 0.75
    cube[:3, 0, 0] = 0.0
    cube[3, 0, 0] = 1.5
    # cell (1, 1): saturated only at t=0 -> freq = 0.25
    cube[0, 1, 1] = 0.0
    cube[1:, 1, 1] = 2.0
    # cell (2, 3): never saturated -> freq = 0
    cube[:, 2, 3] = 3.0
    # cell (1, 2): always saturated -> freq = 1.0
    cube[:, 1, 2] = -0.1
    return cube


class TestPureNumpy:

    def test_basic_frequencies(self, small_cube):
        freq = compute_saturation_frequency_pure_numpy(small_cube, threshold=0.0)
        assert freq[0, 0] == pytest.approx(0.75)
        assert freq[1, 1] == pytest.approx(0.25)
        assert freq[2, 3] == pytest.approx(0.0)
        assert freq[1, 2] == pytest.approx(1.0)

    def test_returns_float32(self, small_cube):
        freq = compute_saturation_frequency_pure_numpy(small_cube)
        assert freq.dtype == np.float32

    def test_shape_matches_spatial(self, small_cube):
        freq = compute_saturation_frequency_pure_numpy(small_cube)
        assert freq.shape == small_cube.shape[1:]

    def test_threshold_changes_frequency(self, small_cube):
        # cell (0,0) is at depth 0,0,0,1.5 — with threshold=0.5,
        # all three "0" timesteps are still <= 0.5, so 3/4
        # but with threshold=2.0 the 1.5 timestep also counts -> 4/4
        freq_thr_05 = compute_saturation_frequency_pure_numpy(
            small_cube, threshold=0.5)
        freq_thr_20 = compute_saturation_frequency_pure_numpy(
            small_cube, threshold=2.0)
        assert freq_thr_05[0, 0] == pytest.approx(0.75)
        assert freq_thr_20[0, 0] == pytest.approx(1.0)

    def test_active_mask_nans_outside(self, small_cube):
        mask = np.zeros((3, 4), dtype=bool)
        mask[0, 0] = True   # only this cell is "inside basin"
        freq = compute_saturation_frequency_pure_numpy(
            small_cube, threshold=0.0, active_mask=mask)
        assert not np.isnan(freq[0, 0])
        assert np.isnan(freq[2, 3])

    def test_zero_timesteps_raises(self):
        empty = np.zeros((0, 5, 5), dtype=np.float32)
        with pytest.raises(ValueError, match="zero timesteps"):
            compute_saturation_frequency_pure_numpy(empty)

    def test_wrong_ndim_raises(self):
        bad = np.zeros((5, 5), dtype=np.float32)
        with pytest.raises(ValueError, match="3D"):
            compute_saturation_frequency_pure_numpy(bad)

    def test_mask_size_mismatch_raises(self, small_cube):
        wrong_mask = np.zeros((10, 10), dtype=bool)
        with pytest.raises(ValueError, match="active_mask shape"):
            compute_saturation_frequency_pure_numpy(
                small_cube, active_mask=wrong_mask)


class TestLoopPython:
    """Naive loop must match NumPy on every input."""

    def test_loop_matches_numpy(self, small_cube):
        a = compute_saturation_frequency_pure_numpy(small_cube, threshold=0.0)
        b = compute_saturation_frequency_loop_python(small_cube, threshold=0.0)
        np.testing.assert_allclose(a, b, atol=1e-7)

    def test_loop_matches_numpy_with_threshold(self, small_cube):
        a = compute_saturation_frequency_pure_numpy(small_cube, threshold=1.0)
        b = compute_saturation_frequency_loop_python(small_cube, threshold=1.0)
        np.testing.assert_allclose(a, b, atol=1e-7)


@pytest.mark.skipif(not numba_available(),
                    reason="Numba not installed in this environment.")
class TestNumba:
    """Numba kernel must match NumPy bit-for-bit on every input."""

    def test_numba_matches_numpy(self, small_cube):
        a = compute_saturation_frequency_pure_numpy(small_cube, threshold=0.0)
        b = compute_saturation_frequency_numba(small_cube, threshold=0.0)
        np.testing.assert_allclose(a, b, atol=1e-7)

    def test_numba_matches_numpy_with_random_cube(self):
        rng = np.random.default_rng(42)
        cube = rng.uniform(-0.5, 5.0, size=(50, 30, 40)).astype(np.float32)
        a = compute_saturation_frequency_pure_numpy(cube, threshold=0.05)
        b = compute_saturation_frequency_numba(cube, threshold=0.05)
        np.testing.assert_allclose(a, b, atol=1e-7)

    def test_numba_with_active_mask(self, small_cube):
        mask = np.array([[1, 0, 0, 0],
                         [0, 1, 1, 0],
                         [0, 0, 0, 0]], dtype=bool)
        a = compute_saturation_frequency_pure_numpy(
            small_cube, threshold=0.0, active_mask=mask)
        b = compute_saturation_frequency_numba(
            small_cube, threshold=0.0, active_mask=mask)
        # Use equal_nan=True since both should put NaNs at the same cells
        np.testing.assert_allclose(a, b, atol=1e-7, equal_nan=True)


class TestDispatcher:

    def test_auto_picks_implementation(self, small_cube):
        """auto should return same answer as numpy (regardless of which kernel it picks)."""
        ref = compute_saturation_frequency_pure_numpy(small_cube)
        out = compute_saturation_frequency(small_cube, impl="auto")
        np.testing.assert_allclose(ref, out, atol=1e-7)

    def test_numpy_explicit(self, small_cube):
        ref = compute_saturation_frequency_pure_numpy(small_cube)
        out = compute_saturation_frequency(small_cube, impl="numpy")
        np.testing.assert_allclose(ref, out, atol=1e-7)

    def test_loop_explicit(self, small_cube):
        ref = compute_saturation_frequency_pure_numpy(small_cube)
        out = compute_saturation_frequency(small_cube, impl="loop")
        np.testing.assert_allclose(ref, out, atol=1e-7)

    def test_unknown_impl_raises(self, small_cube):
        with pytest.raises(ValueError, match="Unknown impl"):
            compute_saturation_frequency(small_cube, impl="cuda")
