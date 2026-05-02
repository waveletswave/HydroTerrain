"""Tests for the time-series readers."""
import pytest
import pandas as pd

from hydroterrain.io.timeseries import (
    AggregatedValuesReader,
    SaturationExtentReader,
    StreamflowReader,
)


class TestAggregatedValuesReader:

    def test_load_returns_dataframe_with_datetime_index(self, mini_aggregated):
        df = AggregatedValuesReader(mini_aggregated).load()
        assert isinstance(df, pd.DataFrame)
        assert isinstance(df.index, pd.DatetimeIndex)
        assert df.index.name == "Date"

    def test_load_parses_correct_number_of_rows(self, mini_aggregated):
        df = AggregatedValuesReader(mini_aggregated).load()
        assert len(df) == 3

    def test_load_parses_dates_correctly(self, mini_aggregated):
        df = AggregatedValuesReader(mini_aggregated).load()
        assert df.index[0] == pd.Timestamp("2016-01-01 00:00:00")
        assert df.index[-1] == pd.Timestamp("2016-01-01 02:00:00")

    def test_load_preserves_named_columns(self, mini_aggregated):
        df = AggregatedValuesReader(mini_aggregated).load()
        assert "Precip(m)" in df.columns
        assert "TotalET" in df.columns
        # The Date column should be the index, not a column
        assert "Date" not in df.columns

    def test_load_values_are_numeric(self, mini_aggregated):
        df = AggregatedValuesReader(mini_aggregated).load()
        assert df["Precip(m)"].iloc[1] == pytest.approx(0.005)
        assert df["TotalET"].iloc[2] == pytest.approx(0.002)

    def test_list_columns_does_not_load_full_file(self, mini_aggregated):
        cols = AggregatedValuesReader(mini_aggregated).list_columns()
        assert cols == ["Date", "Precip(m)", "TotalET", "IExcess(m)"]

    def test_missing_file_raises_filenotfound(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            AggregatedValuesReader(tmp_path / "does_not_exist").load()


class TestSaturationExtentReader:

    def test_load_returns_series(self, mini_saturation_extent):
        s = SaturationExtentReader(mini_saturation_extent).load()
        assert isinstance(s, pd.Series)
        assert s.name == "saturation_pct"
        assert isinstance(s.index, pd.DatetimeIndex)

    def test_load_parses_dot_format_dates(self, mini_saturation_extent):
        # saturation_extent uses MM.DD.YYYY (dots), unlike Aggregated.Values
        s = SaturationExtentReader(mini_saturation_extent).load()
        assert s.index[0] == pd.Timestamp("2016-01-01 00:00:00")
        assert s.index[-1] == pd.Timestamp("2016-01-01 02:00:00")

    def test_load_parses_percentage_values(self, mini_saturation_extent):
        s = SaturationExtentReader(mini_saturation_extent).load()
        assert s.iloc[0] == pytest.approx(0.0000)
        assert s.iloc[1] == pytest.approx(5.1234)
        assert s.iloc[2] == pytest.approx(12.987)


class TestStreamflowReader:

    def test_load_returns_six_numeric_columns(self, mini_streamflow):
        df = StreamflowReader(mini_streamflow).load()
        assert list(df.columns) == ["Q0", "Q1", "Q2", "Q3", "Q4", "Q5"]

    def test_load_strips_totals_tag(self, mini_streamflow):
        # The trailing "Totals" string shouldn't appear in the dataframe
        df = StreamflowReader(mini_streamflow).load()
        for col in df.columns:
            assert df[col].dtype.kind in ("f", "i")  # numeric, not object

    def test_load_parses_signed_values(self, mini_streamflow):
        df = StreamflowReader(mini_streamflow).load()
        assert df["Q3"].iloc[1] == pytest.approx(6.7034)
        assert df["Q4"].iloc[1] == pytest.approx(-2.7705)
