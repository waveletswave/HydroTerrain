"""Figure-generation modules for the HydroTerrain toolkit."""
from hydroterrain.figures.comparison import make_scenario_comparison_figure
from hydroterrain.figures.spatial_map import make_spatial_saturation_figure
from hydroterrain.figures.soildepth_map import make_soildepth_comparison_figure

__all__ = [
    "make_scenario_comparison_figure",
    "make_spatial_saturation_figure",
    "make_soildepth_comparison_figure",
]
