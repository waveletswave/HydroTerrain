"""Side-by-side saturation-frequency map comparison figure.

Layout (1 row x 3 cols):

    +-------------------+-------------------+-------------------+
    | uniform (2 m)     | variable          | difference        |
    | sat freq (color)  | sat freq (color)  | (var - unif)      |
    +-------------------+-------------------+-------------------+

Color conventions
-----------------
* Sat-freq panels: ``viridis`` (sequential, perceptually uniform).
  Same vmin/vmax across both panels for fair side-by-side reading.
* Difference panel: ``RdBu_r`` (diverging, red = variable saturates more,
  blue = uniform saturates more). Symmetric around 0.

Why this figure matters
-----------------------
The 4-panel time-series comparison from Day 2 shows the *aggregate*
consequence of swapping uniform-2m for variable-depth soil. THIS map
shows *where in the basin* that change is happening. If the difference
panel concentrates in valley-bottom convergent topography, that's
direct visual evidence for the terrain-coevolution argument from the
April 4 report.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from hydroterrain.config import Scenario
from hydroterrain.io.spatial import TableDepthMapReader
from hydroterrain.spatial.saturation_freq import compute_saturation_frequency


def _load_freq(scenario: Scenario, threshold: float) -> tuple[np.ndarray, np.ndarray]:
    """Load the WT cube for one scenario, return (freq_map, active_mask)."""
    rdr = TableDepthMapReader(
        scenario.output_path("table_depth_map"),
        ny=scenario.ny, nx=scenario.nx,
    )
    cube = rdr.load()
    mask = rdr.active_mask()
    freq = compute_saturation_frequency(cube, threshold=threshold, active_mask=mask)
    return freq, mask


def make_spatial_saturation_figure(
    scenario_unif: Scenario,
    scenario_var: Scenario,
    out_path: Path | str,
    threshold: float = 0.05,
) -> Path:
    """Create the 3-panel (uniform, variable, difference) saturation-freq figure.

    Parameters
    ----------
    scenario_unif, scenario_var : Scenario
        Two scenarios sharing the same basin (same NY, NX, mask).
    out_path : Path or str
        Where to save the PNG.
    threshold : float
        Water-table-depth threshold for "saturated" (m). Default 0.05 m
        (top 5 cm) gives a slightly less brittle definition than the
        strict ``z <= 0`` and is a common choice in the VSA literature.

    Returns
    -------
    Path
        The saved figure path.
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    if (scenario_unif.ny, scenario_unif.nx) != (scenario_var.ny, scenario_var.nx):
        raise ValueError(
            "Scenarios have different grid sizes; cannot diff. "
            f"unif: {scenario_unif.ny}x{scenario_unif.nx}, "
            f"var:  {scenario_var.ny}x{scenario_var.nx}"
        )

    freq_u, mask_u = _load_freq(scenario_unif, threshold)
    freq_v, mask_v = _load_freq(scenario_var, threshold)

    # Joint mask: active in BOTH scenarios (avoid edge artifacts)
    joint_mask = mask_u & mask_v
    freq_u = np.where(joint_mask, freq_u, np.nan)
    freq_v = np.where(joint_mask, freq_v, np.nan)
    diff = freq_v - freq_u
    diff = np.where(joint_mask, diff, np.nan)

    # Common color scale for the two sat-freq panels for fair comparison
    vmax_freq = float(np.nanmax(np.maximum(np.nan_to_num(freq_u, nan=0),
                                            np.nan_to_num(freq_v, nan=0))))
    if vmax_freq <= 0:
        vmax_freq = 1e-3
    vmax_diff = float(np.nanmax(np.abs(diff))) or 1e-3

    fig, axes = plt.subplots(1, 3, figsize=(15, 5))

    # Panel 1: uniform
    im0 = axes[0].imshow(freq_u, cmap="viridis", vmin=0, vmax=vmax_freq,
                          interpolation="nearest", origin="upper")
    axes[0].set_title(f"(a) {scenario_unif.name}\nuniform 2 m")
    axes[0].set_xlabel("Column")
    axes[0].set_ylabel("Row")
    fig.colorbar(im0, ax=axes[0], label=f"Sat-freq (z ≤ {threshold} m)",
                 fraction=0.046, pad=0.04)

    # Panel 2: variable
    im1 = axes[1].imshow(freq_v, cmap="viridis", vmin=0, vmax=vmax_freq,
                          interpolation="nearest", origin="upper")
    axes[1].set_title(f"(b) {scenario_var.name}\nvariable depth")
    axes[1].set_xlabel("Column")
    axes[1].set_ylabel("Row")
    fig.colorbar(im1, ax=axes[1], label=f"Sat-freq (z ≤ {threshold} m)",
                 fraction=0.046, pad=0.04)

    # Panel 3: variable - uniform
    im2 = axes[2].imshow(diff, cmap="RdBu_r", vmin=-vmax_diff, vmax=vmax_diff,
                          interpolation="nearest", origin="upper")
    axes[2].set_title("(c) Difference\n(variable − uniform)")
    axes[2].set_xlabel("Column")
    axes[2].set_ylabel("Row")
    fig.colorbar(im2, ax=axes[2], label="Δ saturation frequency",
                 fraction=0.046, pad=0.04)

    fig.suptitle(
        f"Spatial saturation frequency — basin {scenario_unif.basin}",
        fontsize=13, fontweight="bold",
    )
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path
