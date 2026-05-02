"""4-panel scenario comparison figure: the project centerpiece.

Layout (2x2):

    +---------------------------+---------------------------+
    | (a) Flow Duration Curve  | (b) Hysteresis: monthly   |
    |     uniform vs variable  |     mean A(t) vs Q(t)     |
    +---------------------------+---------------------------+
    | (c) Saturation extent    | (d) Monthly water balance |
    |     time series          |     bar comparison        |
    +---------------------------+---------------------------+

Each panel directly answers a question that outlet-Q-only analysis
cannot: panels (b) and (c) are the strongest "internal mechanism"
evidence that variable depth is doing more than rescaling magnitudes.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from hydroterrain.config import Scenario
from hydroterrain.diagnostics.fdc import compute_fdc
from hydroterrain.diagnostics.hysteresis import compute_hysteresis_pairs
from hydroterrain.diagnostics.water_balance import compute_monthly_water_balance
from hydroterrain.io.timeseries import (
    AggregatedValuesReader,
    SaturationExtentReader,
    StreamflowReader,
)


# Color convention: uniform = warm gray, variable = blue (signal)
_COLOR_UNIF = "#888888"
_COLOR_VAR = "#1f77b4"


def _load_one(scenario: Scenario,
              flow_col: str = "Q1") -> dict:
    """Load all needed time series for one scenario.

    Parameters
    ----------
    scenario : Scenario
    flow_col : str
        Column name in Stream.Flow to use as discharge. ``Q1`` is the
        basin-total inflow column (positive, large magnitude). The
        diagnostics layer is agnostic to which Q column is used; you
        can switch to e.g. ``Q3`` if you confirm a different column
        is the outlet hydrograph for your DHSVM build.

    Returns
    -------
    dict
        With keys: agg, sat, flow, fdc, monthly_wb, hyst_pairs.
    """
    agg = AggregatedValuesReader(scenario.output_path("aggregated")).load()
    sat = SaturationExtentReader(scenario.output_path("saturation_extent")).load()
    sf = StreamflowReader(scenario.output_path("stream_flow")).load()
    flow = sf[flow_col]

    return {
        "agg": agg,
        "sat": sat,
        "flow": flow,
        "fdc": compute_fdc(flow, n_bins=100),
        "monthly_wb": compute_monthly_water_balance(agg),
        "hyst_pairs": compute_hysteresis_pairs(sat, flow),
    }


def _panel_fdc(ax, data_unif: dict, data_var: dict,
               label_unif: str, label_var: str) -> None:
    """Panel (a): flow duration curve overlay."""
    fu, fv = data_unif["fdc"], data_var["fdc"]
    ax.plot(fu["exceedance_pct"], fu["flow"],
            color=_COLOR_UNIF, lw=2, label=label_unif)
    ax.plot(fv["exceedance_pct"], fv["flow"],
            color=_COLOR_VAR, lw=2, label=label_var)
    ax.set_yscale("log")
    ax.set_xlabel("Exceedance probability (%)")
    ax.set_ylabel("Streamflow (DHSVM units)")
    ax.set_title("(a) Flow Duration Curve")
    ax.grid(True, alpha=0.3, which="both")
    ax.legend(loc="upper right", fontsize=9)


def _panel_hysteresis(ax, data_unif: dict, data_var: dict,
                      label_unif: str, label_var: str) -> None:
    """Panel (b): monthly-mean A(t) vs Q(t) trajectory.

    Why monthly mean? Plotting all hourly points yields a hairball.
    Monthly means trace a clean seasonal hysteresis loop that's the
    high-level fingerprint of the basin's behavior.
    """
    for data, color, label in [
        (data_unif, _COLOR_UNIF, label_unif),
        (data_var, _COLOR_VAR, label_var),
    ]:
        df = data["hyst_pairs"]
        # Monthly mean
        m = df.resample("ME").mean()
        ax.plot(m["saturation_pct"], m["flow"],
                color=color, lw=1.5, alpha=0.7, label=label, marker="o", ms=4)
        # Mark the trajectory direction by showing first month explicitly
        if len(m) > 0:
            ax.scatter(
                [m["saturation_pct"].iloc[0]], [m["flow"].iloc[0]],
                color=color, marker="s", s=60, zorder=5,
                edgecolors="black", linewidths=0.8,
            )
    ax.set_xlabel("Saturation extent (%)")
    ax.set_ylabel("Streamflow (DHSVM units)")
    ax.set_title("(b) Storage–Discharge Hysteresis (monthly means)")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper left", fontsize=9)


def _panel_saturation_ts(ax, data_unif: dict, data_var: dict,
                         label_unif: str, label_var: str) -> None:
    """Panel (c): saturation extent time series."""
    # Resample to daily mean for a readable line plot
    su = data_unif["sat"].resample("D").mean()
    sv = data_var["sat"].resample("D").mean()
    ax.plot(su.index, su.values, color=_COLOR_UNIF, lw=1.0, alpha=0.8,
            label=label_unif)
    ax.plot(sv.index, sv.values, color=_COLOR_VAR, lw=1.0, alpha=0.8,
            label=label_var)
    ax.set_xlabel("Date")
    ax.set_ylabel("Saturation extent (%)")
    ax.set_title("(c) Daily-mean saturation extent")
    ax.grid(True, alpha=0.3)
    ax.legend(loc="upper right", fontsize=9)


def _panel_water_balance(ax, data_unif: dict, data_var: dict,
                          label_unif: str, label_var: str) -> None:
    """Panel (d): monthly mean water-balance components, side-by-side bars."""
    wbu = data_unif["monthly_wb"].mean()
    wbv = data_var["monthly_wb"].mean()
    cats = ["P_mm", "ET_mm", "Q_mm"]
    cat_labels = ["Precipitation", "ET", "Sat-excess Q"]
    x = np.arange(len(cats))
    width = 0.35
    ax.bar(x - width/2, [wbu[c] for c in cats], width,
           color=_COLOR_UNIF, label=label_unif, edgecolor="black", lw=0.5)
    ax.bar(x + width/2, [wbv[c] for c in cats], width,
           color=_COLOR_VAR, label=label_var, edgecolor="black", lw=0.5)
    ax.set_xticks(x)
    ax.set_xticklabels(cat_labels)
    ax.set_ylabel("Monthly mean (mm)")
    ax.set_title("(d) Mean monthly water balance")
    ax.grid(True, alpha=0.3, axis="y")
    ax.legend(loc="upper right", fontsize=9)


def make_scenario_comparison_figure(
    scenario_unif: Scenario,
    scenario_var: Scenario,
    out_path: Path | str,
    flow_col: str = "Q1",
) -> Path:
    """Create the 4-panel comparison figure for one basin pair.

    Parameters
    ----------
    scenario_unif, scenario_var : Scenario
        Two scenarios to compare. Should share the same basin; the
        function does not enforce this so you can compare any pair.
    out_path : Path or str
        Where to save the PNG.
    flow_col : str
        Stream.Flow column to use as the discharge series.

    Returns
    -------
    Path
        The saved figure path.
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    data_unif = _load_one(scenario_unif, flow_col=flow_col)
    data_var = _load_one(scenario_var, flow_col=flow_col)

    label_unif = f"{scenario_unif.name} (uniform 2 m)"
    label_var  = f"{scenario_var.name} (variable depth)"

    fig, axes = plt.subplots(2, 2, figsize=(12, 9))
    _panel_fdc(axes[0, 0], data_unif, data_var, label_unif, label_var)
    _panel_hysteresis(axes[0, 1], data_unif, data_var, label_unif, label_var)
    _panel_saturation_ts(axes[1, 0], data_unif, data_var, label_unif, label_var)
    _panel_water_balance(axes[1, 1], data_unif, data_var, label_unif, label_var)

    fig.suptitle(
        f"Scenario comparison — basin {scenario_unif.basin}: "
        f"uniform vs variable soil depth",
        fontsize=13, fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path
