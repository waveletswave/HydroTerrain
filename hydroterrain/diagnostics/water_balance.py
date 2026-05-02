"""Monthly water-balance aggregation from DHSVM Aggregated.Values output.

For a closed basin, the volumetric balance over a period [t0, t1] is:

    P  =  ET  +  Q  +  dS  +  residual

where:
    P    = total precipitation entering the basin (m of basin-mean depth)
    ET   = total evapotranspiration leaving the basin
    Q    = total streamflow leaving the basin (saturation excess + sat-flow)
    dS   = change in basin storage (snowpack + soil moisture + canopy)
    residual = closure error (numerical + IExcess routing artifacts)

DHSVM's Aggregated.Values writes these as basin-mean depths in meters
per timestep, so summing within a month yields the monthly cumulative.

Design choice
-------------
We deliberately work directly off Aggregated.Values rather than
Mass.Balance, because (a) Aggregated.Values is human-readable,
(b) its column names map cleanly to the physical balance, and
(c) the reader is already tested in Day 1.
"""
from __future__ import annotations

import pandas as pd


# Required columns. We assert these exist; otherwise the user has a
# different DHSVM version and we want to fail fast with a clear message.
REQUIRED_COLS = ["Precip(m)", "TotalET", "IExcess(m)"]


def compute_monthly_water_balance(agg_df: pd.DataFrame) -> pd.DataFrame:
    """Compute month-by-month water balance from Aggregated.Values.

    Parameters
    ----------
    agg_df : pd.DataFrame
        The full DataFrame returned by ``AggregatedValuesReader.load()``,
        i.e. indexed by datetime and including (at minimum) the columns
        ``Precip(m)``, ``TotalET``, ``IExcess(m)``.

    Returns
    -------
    pd.DataFrame
        One row per calendar month, columns:
            P_mm    : total precipitation (mm)
            ET_mm   : total evapotranspiration (mm)
            Q_mm    : total surface excess (mm), proxy for fast runoff
            P_minus_ET_mm : water available to runoff and storage (mm)
            runoff_ratio  : Q_mm / P_mm (0 if P=0)

    Notes
    -----
    *Q_mm* here is computed from ``IExcess(m)``, the saturation-excess
    runoff per timestep. This is **not** the full outlet discharge
    (which would also include subsurface flow). For comparing scenarios,
    IExcess is the cleanest signal of VSA-driven runoff generation.
    """
    missing = [c for c in REQUIRED_COLS if c not in agg_df.columns]
    if missing:
        raise KeyError(
            f"Aggregated.Values is missing required columns: {missing}. "
            f"Available: {list(agg_df.columns[:10])}..."
        )

    # Convert m to mm (matches scientific report convention)
    p_mm = (agg_df["Precip(m)"] * 1000.0).resample("ME").sum()
    et_mm = (agg_df["TotalET"] * 1000.0).resample("ME").sum()
    q_mm = (agg_df["IExcess(m)"] * 1000.0).resample("ME").sum()

    out = pd.DataFrame({
        "P_mm": p_mm,
        "ET_mm": et_mm,
        "Q_mm": q_mm,
    })
    out["P_minus_ET_mm"] = out["P_mm"] - out["ET_mm"]
    # Runoff ratio is Q/P; guard against zero-P months (shouldn't happen
    # in this data, but keep the function robust)
    out["runoff_ratio"] = out["Q_mm"] / out["P_mm"].where(out["P_mm"] > 0, other=1)
    out.loc[out["P_mm"] == 0, "runoff_ratio"] = 0.0
    return out
