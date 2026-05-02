"""3-panel soil-depth comparison figure.

Shows the *input* difference between two soil-depth treatments side by
side with the same colormap, plus a difference panel:

    +-------------------+-------------------+-------------------+
    | uniform 2 m       | variable depth    | difference        |
    | (constant)        | (PNNL formula)    | (var - unif)      |
    +-------------------+-------------------+-------------------+

Why this matters
----------------
The April 4 report argued that *terrain-coevolved* soil depth recovers
the terrain signal in the hydrologic response. This figure visualizes
the input side of that argument: where the variable-depth treatment
is thicker (red = valley convergences, by PNNL formula) and thinner
(blue = ridges) than the 2 m uniform reference. When read alongside
the spatial saturation-frequency difference figure, the two together
form a *causal* story: thinner soil where storage capacity is reduced
yields higher saturation frequency, and vice versa.
"""
from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np

from hydroterrain.io.soildepth import SoilDepthReader


def make_soildepth_comparison_figure(
    path_uniform: Path | str,
    path_variable: Path | str,
    ny: int, nx: int,
    out_path: Path | str,
    basin_label: str = "",
    sentinel: float = -9999.0,
) -> Path:
    """Build the 3-panel soil-depth comparison figure.

    Parameters
    ----------
    path_uniform, path_variable : Path or str
        Paths to the two soildepth.bin files (e.g. ``soildepth_uniform_2.0m.bin``
        and ``soildepth.bin``).
    ny, nx : int
        Grid dimensions.
    out_path : Path or str
        Output PNG path.
    basin_label : str, optional
        Basin name for the figure title (e.g. "AR" or "CA").
    sentinel : float, optional
        Outside-basin value, default -9999.

    Returns
    -------
    Path
        The saved figure path.
    """
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    rdr_u = SoilDepthReader(path_uniform, ny=ny, nx=nx, sentinel=sentinel)
    rdr_v = SoilDepthReader(path_variable, ny=ny, nx=nx, sentinel=sentinel)

    depth_u = rdr_u.load_masked()
    depth_v = rdr_v.load_masked()

    # Joint mask: cells active in both files (avoids edge artifacts in the diff)
    joint_mask = ~(np.isnan(depth_u) | np.isnan(depth_v))
    depth_u = np.where(joint_mask, depth_u, np.nan)
    depth_v = np.where(joint_mask, depth_v, np.nan)
    diff = depth_v - depth_u
    diff = np.where(joint_mask, diff, np.nan)

    # Color scales
    vmin_d = float(np.nanmin([np.nanmin(depth_u), np.nanmin(depth_v)]))
    vmax_d = float(np.nanmax([np.nanmax(depth_u), np.nanmax(depth_v)]))
    if vmax_d <= vmin_d:
        vmax_d = vmin_d + 1.0
    vmax_diff = float(np.nanmax(np.abs(diff))) or 1e-3

    fig, axes = plt.subplots(1, 3, figsize=(15, 5))

    # Panel 1: uniform
    im0 = axes[0].imshow(depth_u, cmap="viridis", vmin=vmin_d, vmax=vmax_d,
                         interpolation="nearest", origin="upper")
    axes[0].set_title(f"(a) Uniform reference\n(constant {np.nanmin(depth_u):.1f} m)")
    axes[0].set_xlabel("Column")
    axes[0].set_ylabel("Row")
    fig.colorbar(im0, ax=axes[0], label="Soil depth (m)",
                 fraction=0.046, pad=0.04)

    # Panel 2: variable
    im1 = axes[1].imshow(depth_v, cmap="viridis", vmin=vmin_d, vmax=vmax_d,
                         interpolation="nearest", origin="upper")
    axes[1].set_title(
        f"(b) Variable (PNNL coevolution)\n"
        f"range [{np.nanmin(depth_v):.2f}, {np.nanmax(depth_v):.2f}] m"
    )
    axes[1].set_xlabel("Column")
    axes[1].set_ylabel("Row")
    fig.colorbar(im1, ax=axes[1], label="Soil depth (m)",
                 fraction=0.046, pad=0.04)

    # Panel 3: variable - uniform
    im2 = axes[2].imshow(diff, cmap="RdBu_r", vmin=-vmax_diff, vmax=vmax_diff,
                         interpolation="nearest", origin="upper")
    axes[2].set_title(
        f"(c) Difference (variable − uniform)\n"
        f"red = thicker; blue = thinner"
    )
    axes[2].set_xlabel("Column")
    axes[2].set_ylabel("Row")
    fig.colorbar(im2, ax=axes[2], label="Δ soil depth (m)",
                 fraction=0.046, pad=0.04)

    suptitle = "Soil-depth input comparison"
    if basin_label:
        suptitle = f"{suptitle} — basin {basin_label}"
    fig.suptitle(suptitle, fontsize=13, fontweight="bold")
    fig.tight_layout()
    fig.savefig(out_path, dpi=150, bbox_inches="tight")
    plt.close(fig)
    return out_path
