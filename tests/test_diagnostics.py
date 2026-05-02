"""Tests for the diagnostic functions."""
import numpy as np
import pandas as pd
import pytest

from hydroterrain.diagnostics import (
    compute_monthly_water_balance,
    compute_fdc,
    compute_hysteresis_pairs,
    extract_storm_events,
)


# --------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------- #
def _make_synthetic_agg(hours: int = 24 * 31 * 3) -> pd.DataFrame:
    """Build a 3-month-ish synthetic Aggregated.Values DataFrame."""
    idx = pd.date_range("2017-01-01", periods=hours, freq="h")
    rng = np.random.default_rng(0)
    # Precip: zero baseline + occasional spikes
    p = np.zeros(hours)
    p[rng.integers(0, hours, 50)] = rng.uniform(0.001, 0.005, 50)
    # ET: small constant
    et = np.full(hours, 0.0001)
    # IExcess: non-zero only when precip is high
    iexcess = np.where(p > 0.003, p * 0.3, 0.0)
    return pd.DataFrame({
        "Precip(m)": p,
        "TotalET":    et,
        "IExcess(m)": iexcess,
    }, index=idx)


# --------------------------------------------------------------------- #
# Water balance
# --------------------------------------------------------------------- #
class TestMonthlyWaterBalance:

    def test_returns_one_row_per_month(self):
        agg = _make_synthetic_agg(hours=24 * 31 * 3)
        wb = compute_monthly_water_balance(agg)
        # 3 months of data spanning Jan-Mar
        assert 3 <= len(wb) <= 4

    def test_columns_are_correct(self):
        agg = _make_synthetic_agg()
        wb = compute_monthly_water_balance(agg)
        for col in ("P_mm", "ET_mm", "Q_mm", "P_minus_ET_mm", "runoff_ratio"):
            assert col in wb.columns

    def test_units_converted_to_mm(self):
        agg = _make_synthetic_agg()
        wb = compute_monthly_water_balance(agg)
        # Precip values were in [0.001, 0.005] m. After x1000 to mm,
        # monthly totals must be larger than any single hourly value
        assert wb["P_mm"].max() > 1.0   # plenty of mm in any storm month

    def test_runoff_ratio_zero_for_dry_month(self):
        idx = pd.date_range("2017-01-01", periods=24 * 31, freq="h")
        agg = pd.DataFrame({
            "Precip(m)": np.zeros(len(idx)),
            "TotalET":    np.zeros(len(idx)),
            "IExcess(m)": np.zeros(len(idx)),
        }, index=idx)
        wb = compute_monthly_water_balance(agg)
        assert (wb["runoff_ratio"] == 0).all()

    def test_missing_columns_raises(self):
        bad = pd.DataFrame({"foo": [1, 2, 3]},
                           index=pd.date_range("2017-01-01", periods=3, freq="h"))
        with pytest.raises(KeyError, match="missing required columns"):
            compute_monthly_water_balance(bad)


# --------------------------------------------------------------------- #
# FDC
# --------------------------------------------------------------------- #
class TestFDC:

    def test_returns_correct_n_bins(self):
        flow = pd.Series(np.random.default_rng(0).uniform(0, 10, 1000))
        fdc = compute_fdc(flow, n_bins=50)
        assert len(fdc) == 50

    def test_columns(self):
        flow = pd.Series([1.0, 2.0, 3.0, 4.0, 5.0])
        fdc = compute_fdc(flow, n_bins=10)
        assert list(fdc.columns) == ["exceedance_pct", "flow"]

    def test_high_flow_at_low_exceedance(self):
        flow = pd.Series(np.arange(1, 101, dtype=float))
        fdc = compute_fdc(flow, n_bins=10)
        # Lowest exceedance = highest flow
        first_exc = fdc.iloc[0]
        last_exc = fdc.iloc[-1]
        assert first_exc["flow"] > last_exc["flow"]

    def test_handles_nan_values(self):
        flow = pd.Series([1.0, np.nan, 3.0, 4.0, np.nan, 5.0])
        fdc = compute_fdc(flow, n_bins=10)
        assert fdc["flow"].notna().all()

    def test_empty_after_dropna_raises(self):
        flow = pd.Series([np.nan, np.nan, np.nan])
        with pytest.raises(ValueError, match="empty"):
            compute_fdc(flow)


# --------------------------------------------------------------------- #
# Hysteresis
# --------------------------------------------------------------------- #
class TestHysteresisPairs:

    def test_inner_join(self):
        idx_a = pd.date_range("2017-01-01", periods=10, freq="h")
        idx_b = pd.date_range("2017-01-01 03:00", periods=10, freq="h")
        sat = pd.Series(np.arange(10, dtype=float), index=idx_a)
        flow = pd.Series(np.arange(10, dtype=float), index=idx_b)
        df = compute_hysteresis_pairs(sat, flow)
        # Overlap between idx_a (00..09) and idx_b (03..12) is 7 hours
        assert len(df) == 7
        assert list(df.columns) == ["saturation_pct", "flow"]

    def test_drops_nan(self):
        idx = pd.date_range("2017-01-01", periods=5, freq="h")
        sat = pd.Series([1, 2, np.nan, 4, 5], index=idx, dtype=float)
        flow = pd.Series([1, 2, 3, 4, np.nan], index=idx, dtype=float)
        df = compute_hysteresis_pairs(sat, flow)
        # Only rows 0, 1, 3 survive (rows 2 and 4 have a NaN)
        assert len(df) == 3


class TestExtractStormEvents:

    def test_no_events_when_flow_is_constant(self):
        idx = pd.date_range("2017-01-01", periods=100, freq="h")
        flow = pd.Series(np.ones(100), index=idx)
        events = extract_storm_events(flow)
        assert events == []

    def test_finds_single_clear_peak(self):
        idx = pd.date_range("2017-01-01", periods=200, freq="h")
        flow = np.zeros(200)
        flow[100] = 10.0
        events = extract_storm_events(
            pd.Series(flow, index=idx),
            threshold_quantile=0.95,
            min_separation_hours=24,
        )
        assert len(events) == 1
        assert events[0].peak_flow == pytest.approx(10.0)

    def test_min_separation_dedups_close_peaks(self):
        idx = pd.date_range("2017-01-01", periods=300, freq="h")
        flow = np.zeros(300)
        flow[100] = 10.0
        flow[105] = 12.0   # very close to peak at 100
        flow[200] = 8.0    # far away
        events = extract_storm_events(
            pd.Series(flow, index=idx),
            threshold_quantile=0.95,
            min_separation_hours=48,
        )
        # Should pick the highest peak (12 at idx 105) and the far one (8 at 200)
        assert len(events) == 2
        peaks = sorted(e.peak_flow for e in events)
        assert peaks == pytest.approx([8.0, 12.0])

    def test_event_window_clips_to_series_range(self):
        idx = pd.date_range("2017-01-01", periods=50, freq="h")
        flow = np.zeros(50)
        flow[2] = 100.0   # peak near start, pre_window = 24h would underflow
        events = extract_storm_events(
            pd.Series(flow, index=idx),
            threshold_quantile=0.9,
            pre_window_hours=24,
        )
        assert events[0].start >= idx[0]
