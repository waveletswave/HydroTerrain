"""Readers for DHSVM time-series outputs (text format).

These readers handle three core text outputs:

1. ``Aggregated.Values`` — 62-column basin-aggregated time series with
   header, space-separated, date format ``MM/DD/YYYY-HH:MM:SS``.
   Contains all the variables we need for storage-discharge hysteresis,
   water balance, and ET partitioning.

2. ``saturation_extent.txt`` — 2-column basin VSA fraction over time,
   no header, date format ``MM.DD.YYYY-HH:MM:SS``. Values are percent.

3. ``Stream.Flow`` — 8-column file with basin-totals streamflow,
   no header, date format ``MM.DD.YYYY-HH:MM:SS``. The numeric columns
   are basin-level outflow totals.

Design notes
------------
All readers return ``pd.DataFrame`` indexed by a parsed ``DatetimeIndex``,
so downstream diagnostics can join across readers via the index. Readers
deliberately do NOT cache — the caller decides when to load. Files are
~9 MB max, fitting easily in memory.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


# ---------------------------------------------------------------------
# Date format constants (DHSVM uses two slightly different formats)
# ---------------------------------------------------------------------
_DATE_FMT_SLASH = "%m/%d/%Y-%H:%M:%S"   # Aggregated.Values, Mass.Balance
_DATE_FMT_DOT   = "%m.%d.%Y-%H:%M:%S"   # saturation_extent, Stream.Flow, Streamflow.Only


# ---------------------------------------------------------------------
# AggregatedValuesReader
# ---------------------------------------------------------------------
class AggregatedValuesReader:
    """Reader for ``<prefix>Aggregated.Values``.

    Parameters
    ----------
    path : Path or str
        Path to the file.

    Attributes
    ----------
    path : Path
        The configured file path.
    """

    def __init__(self, path: Path | str):
        self.path = Path(path)

    def load(self) -> pd.DataFrame:
        """Load the full file into a DataFrame indexed by datetime.

        Returns
        -------
        pd.DataFrame
            Index: ``datetime`` (parsed from column 1).
            Columns: 61 named variables (the original 62 minus the date column).

        Raises
        ------
        FileNotFoundError
            If the file does not exist.
        ValueError
            If the file is empty or cannot be parsed.
        """
        if not self.path.exists():
            raise FileNotFoundError(f"Aggregated.Values not found: {self.path}")

        # First line is header; columns are whitespace-separated.
        # Several columns have ".StoryN" suffixes that pandas tolerates fine.
        df = pd.read_csv(
            self.path,
            sep=r"\s+",
            engine="python",
        )
        if df.empty:
            raise ValueError(f"Aggregated.Values is empty: {self.path}")
        if "Date" not in df.columns:
            raise ValueError(
                f"Expected 'Date' column in {self.path}; got {df.columns[:5].tolist()}"
            )

        df["Date"] = pd.to_datetime(df["Date"], format=_DATE_FMT_SLASH)
        df = df.set_index("Date").sort_index()
        return df

    def list_columns(self) -> list[str]:
        """Cheap header-only inspection: return the column names."""
        if not self.path.exists():
            raise FileNotFoundError(f"Aggregated.Values not found: {self.path}")
        with self.path.open() as f:
            header = f.readline().strip().split()
        return header


# ---------------------------------------------------------------------
# SaturationExtentReader
# ---------------------------------------------------------------------
class SaturationExtentReader:
    """Reader for ``<prefix>saturation_extent.txt``.

    The file is two whitespace-separated columns with NO header:
    ``date  percent_saturated_area``.
    """

    def __init__(self, path: Path | str):
        self.path = Path(path)

    def load(self) -> pd.Series:
        """Load the saturation-extent series.

        Returns
        -------
        pd.Series
            Name: ``saturation_pct``.
            Index: ``datetime``.
            Values: percent of basin area that is saturated (float).
        """
        if not self.path.exists():
            raise FileNotFoundError(f"saturation_extent.txt not found: {self.path}")

        df = pd.read_csv(
            self.path,
            sep=r"\s+",
            engine="python",
            header=None,
            names=["date", "saturation_pct"],
        )
        if df.empty:
            raise ValueError(f"saturation_extent.txt is empty: {self.path}")

        df["date"] = pd.to_datetime(df["date"], format=_DATE_FMT_DOT)
        return df.set_index("date")["saturation_pct"].sort_index().rename("saturation_pct")


# ---------------------------------------------------------------------
# StreamflowReader (Stream.Flow basin totals)
# ---------------------------------------------------------------------
class StreamflowReader:
    """Reader for ``<prefix>Stream.Flow``.

    The file has 8 fields per line: a date plus 6 numeric basin-totals
    columns, plus a literal ``"Totals"`` tag at the end. We keep the
    six numeric columns under generic names ``Q0..Q5`` and let the
    diagnostics layer pick the right column by convention.

    Convention based on DHSVM source: the 6 numerics correspond to
    ``Inflow Lateral Storage Outflow Storage Storage`` (DHSVM aggregates
    multiple internal flows here). The most useful column for outlet
    discharge is typically column index 3 (``Q3`` below); the toolkit's
    diagnostics module will name this clearly later.
    """

    def __init__(self, path: Path | str):
        self.path = Path(path)

    def load(self) -> pd.DataFrame:
        """Load the basin-totals streamflow.

        Returns
        -------
        pd.DataFrame
            Index: datetime.
            Columns: ``Q0, Q1, Q2, Q3, Q4, Q5`` (basin-totals quantities).
        """
        if not self.path.exists():
            raise FileNotFoundError(f"Stream.Flow not found: {self.path}")

        # 7 numeric columns = date + 6 numerics; last token is literal "Totals".
        df = pd.read_csv(
            self.path,
            sep=r"\s+",
            engine="python",
            header=None,
            names=["date", "Q0", "Q1", "Q2", "Q3", "Q4", "Q5", "_tag"],
        )
        if df.empty:
            raise ValueError(f"Stream.Flow is empty: {self.path}")

        df["date"] = pd.to_datetime(df["date"], format=_DATE_FMT_DOT)
        df = df.set_index("date").sort_index()
        return df[["Q0", "Q1", "Q2", "Q3", "Q4", "Q5"]]
