"""HydroTerrain: diagnostic toolkit for DHSVM outputs."""

__version__ = "0.4.0"

from hydroterrain.config import Scenario, ScenarioSet, load_scenarios
from hydroterrain.io.timeseries import (
    AggregatedValuesReader,
    SaturationExtentReader,
    StreamflowReader,
)
from hydroterrain.io.spatial import TableDepthMapReader
from hydroterrain.io.soildepth import SoilDepthReader
from hydroterrain.diagnostics import (
    compute_monthly_water_balance,
    compute_fdc,
    compute_hysteresis_pairs,
    extract_storm_events,
)
from hydroterrain.spatial import (
    compute_saturation_frequency,
    numba_available,
)
from hydroterrain.figures import (
    make_scenario_comparison_figure,
    make_spatial_saturation_figure,
    make_soildepth_comparison_figure,
)

__all__ = [
    # Config
    "Scenario", "ScenarioSet", "load_scenarios",
    # I/O
    "AggregatedValuesReader", "SaturationExtentReader",
    "StreamflowReader", "TableDepthMapReader", "SoilDepthReader",
    # Diagnostics
    "compute_monthly_water_balance", "compute_fdc",
    "compute_hysteresis_pairs", "extract_storm_events",
    # Spatial
    "compute_saturation_frequency", "numba_available",
    # Figures
    "make_scenario_comparison_figure",
    "make_spatial_saturation_figure",
    "make_soildepth_comparison_figure",
]
