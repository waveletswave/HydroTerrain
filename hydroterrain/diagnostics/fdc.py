"""Flow Duration Curve (FDC) computation.

The FDC is the empirical exceedance distribution of a flow time series,
plotted as discharge (Y) vs exceedance probability (X). It's the
standard hydrologic visualization for comparing scenarios because:

  - the **wet tail** (low exceedance %) shows peak flow behavior
  - the **mid-range** (~30-70%) shows storm response
  - the **dry tail** (high exceedance %) shows baseflow / recession

Comparing the same basin under different soil-depth scenarios isolates
how storage capacity reshapes the flow distribution — exactly the
kind of plot from the April 4 report (Figures 1 and 2).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def compute_fdc(flow: pd.Series, n_bins: int = 100) -> pd.DataFrame:
    """Compute an empirical flow duration curve.

    Parameters
    ----------
    flow : pd.Series
        Flow time series (any units). NaN values are dropped before computing.
    n_bins : int, optional
        Number of points along the FDC (default 100, evenly spaced in
        exceedance percent from 0.5% to 99.5%).

    Returns
    -------
    pd.DataFrame
        Columns:
            exceedance_pct : float in [0.5, 99.5]
            flow           : the flow value at that exceedance level

    Notes
    -----
    Exceedance probability of value q is defined as
        P(Q > q) = (rank - 0.5) / N
    using the Hazen plotting position (mid-rank). We resample to a
    fixed n_bins grid so different scenarios are directly comparable.
    """
    f = flow.dropna().to_numpy()
    if f.size == 0:
        raise ValueError("Flow series is empty after dropping NaNs.")

    sorted_desc = np.sort(f)[::-1]
    n = sorted_desc.size

    # Hazen plotting position: rank goes 1..n, exceedance = (rank-0.5)/n
    rank = np.arange(1, n + 1, dtype=np.float64)
    exceedance_emp = (rank - 0.5) / n * 100.0   # percent

    # Resample onto an evenly spaced grid for cross-scenario comparability
    target_pct = np.linspace(0.5, 99.5, n_bins)
    flow_resampled = np.interp(target_pct, exceedance_emp, sorted_desc)

    return pd.DataFrame({
        "exceedance_pct": target_pct,
        "flow": flow_resampled,
    })
