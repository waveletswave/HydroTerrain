"""Observation-vs-simulation FDC comparison (manuscript-phase, stub).

This module is reserved for the post-fire manuscript work. The course
project deliverable focuses on internal-state diagnostics (saturation,
hysteresis, spatial saturation frequency) — comparing simulated to
observed hydrographs requires:

  1. an Observed-streamflow reader (USGS gauge CSV / NWIS service output)
  2. unit reconciliation (USGS cfs or m^3/s vs DHSVM internal units)
  3. timezone alignment between gauge and model
  4. a 4-line FDC layout overlaying observations on each scenario

None of those touch the diagnostics engine; they are extensions on top of
existing readers and figures. We commit to the API up front so that
when manuscript work resumes, scenarios.yaml only needs an
``observed_flow_path`` field added per scenario — no breaking changes.

Planned target figure layout (referenced in the project README):

    figure_obs_comparison_unif:
        FDC overlay with 4 lines:
            - AR observed (USGS) — solid black
            - CA observed (USGS) — solid red
            - AR_unif simulated  — dashed black
            - CA_unif simulated  — dashed red

    figure_obs_comparison_var:
        Same lines, but using AR_var / CA_var simulated.

This split (one panel per soil-depth treatment, all basins overlaid)
is intentionally chosen so the reader sees how *terrain signal recovery*
manifests in obs-comparable space.
"""
from __future__ import annotations

from pathlib import Path


def make_obs_vs_sim_fdc_figure(*args, **kwargs) -> Path:
    """Generate the 4-line observed-vs-simulated FDC figure.

    NOT IMPLEMENTED in the course-project phase.

    Parameters (planned)
    --------------------
    scenarios : list[Scenario]
        Simulated scenarios to include (typically all sharing one
        soil-depth treatment, e.g. all uniform-2m, or all variable).
    observed_paths : dict[str, Path]
        Mapping ``basin_code -> path_to_obs_csv``.
    out_path : Path or str
        Output PNG path.
    plotting_position : str
        ``"hazen"`` or ``"weibull"``; default ``"weibull"``.
    log_x : bool
        If True, use log-x for the dry tail. Default True.

    Raises
    ------
    NotImplementedError
        Always — this function is reserved for post-course manuscript work.
    """
    raise NotImplementedError(
        "Observed-vs-simulated FDC comparison is reserved for the "
        "post-fire manuscript phase. See module docstring for the "
        "planned API and figure layout."
    )
