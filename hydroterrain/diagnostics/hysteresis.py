"""Storage–discharge hysteresis: the centerpiece diagnostic.

When you plot basin saturation extent A(t) (% of cells saturated)
against streamflow Q(t) for a single storm event and trace the
trajectory through time, you typically get a loop, not a line. The
shape of that loop is a fingerprint of the basin's runoff generation
mechanism:

  - **clockwise loops** : runoff peaks BEFORE saturation peaks →
    saturation excess driven (VSA expanding during the rising limb)
  - **counter-clockwise loops** : runoff lags saturation → subsurface
    storage filling first, then releasing
  - **figure-eight or thin loops** : mixed mechanisms

For this project, the diagnostic value is *comparative*: the same
basin under uniform-depth vs variable-depth should show systematically
different loop shapes if the soil-depth treatment is changing the
underlying mechanism, not just rescaling magnitudes.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd


def compute_hysteresis_pairs(
    saturation: pd.Series,
    flow: pd.Series,
) -> pd.DataFrame:
    """Align saturation extent and streamflow on a common datetime index.

    Parameters
    ----------
    saturation : pd.Series
        Basin saturation extent (%), datetime-indexed.
    flow : pd.Series
        Streamflow time series, datetime-indexed.

    Returns
    -------
    pd.DataFrame
        Inner-joined on datetime, columns:
            saturation_pct : float
            flow           : float
        Rows where either series has NaN are dropped.
    """
    # inner join via the index; drop any rows with NaN in either
    df = pd.concat(
        [saturation.rename("saturation_pct"), flow.rename("flow")],
        axis=1, join="inner",
    ).dropna()
    return df


@dataclass
class StormEvent:
    """A single storm window selected from the time series."""
    start: pd.Timestamp
    end: pd.Timestamp
    peak_flow: float
    peak_saturation: float

    @property
    def duration_hours(self) -> int:
        return int((self.end - self.start).total_seconds() // 3600)


def extract_storm_events(
    flow: pd.Series,
    threshold_quantile: float = 0.95,
    pre_window_hours: int = 24,
    post_window_hours: int = 72,
    min_separation_hours: int = 96,
) -> list[StormEvent]:
    """Identify storm events by peaks-over-threshold on the flow series.

    Algorithm
    ---------
    1. Compute the threshold as ``flow.quantile(threshold_quantile)``.
    2. Find local maxima where flow > threshold.
    3. Merge maxima closer than ``min_separation_hours`` (keep highest).
    4. Build event windows: ``[peak - pre_window, peak + post_window]``.

    Parameters
    ----------
    flow : pd.Series
        Hourly flow series, datetime-indexed.
    threshold_quantile : float
        Quantile defining "storm peaks" (default 0.95 = top 5%).
    pre_window_hours : int
        Hours before the peak to include in the event window.
    post_window_hours : int
        Hours after the peak to include.
    min_separation_hours : int
        Minimum hours between two distinct event peaks.

    Returns
    -------
    list[StormEvent]
        Events, ordered by peak time.

    Notes
    -----
    Exposing all four parameters keeps the function transparent and
    auditable. The defaults are tuned for hourly DHSVM output of
    small Appalachian catchments; adjust for other settings.
    """
    if flow.empty:
        return []

    threshold = float(flow.quantile(threshold_quantile))
    above = flow[flow > threshold]
    if above.empty:
        return []

    # Greedy peak-picking: walk in flow-descending order, accept if
    # the candidate peak is at least min_separation_hours away from
    # all already-accepted peaks.
    sorted_peaks = above.sort_values(ascending=False)
    accepted: list[pd.Timestamp] = []
    sep = pd.Timedelta(hours=min_separation_hours)

    for ts in sorted_peaks.index:
        if all(abs(ts - a) >= sep for a in accepted):
            accepted.append(ts)
    accepted.sort()

    pre = pd.Timedelta(hours=pre_window_hours)
    post = pd.Timedelta(hours=post_window_hours)
    events: list[StormEvent] = []
    for peak_ts in accepted:
        start = peak_ts - pre
        end = peak_ts + post
        # Clip to series range
        start = max(start, flow.index.min())
        end = min(end, flow.index.max())
        events.append(StormEvent(
            start=start,
            end=end,
            peak_flow=float(flow.loc[peak_ts]),
            peak_saturation=float("nan"),  # filled in by caller if needed
        ))
    return events
