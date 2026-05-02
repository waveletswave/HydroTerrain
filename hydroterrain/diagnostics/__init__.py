"""Diagnostic modules: water balance, flow duration curves, hysteresis."""
from hydroterrain.diagnostics.water_balance import compute_monthly_water_balance
from hydroterrain.diagnostics.fdc import compute_fdc
from hydroterrain.diagnostics.hysteresis import (
    compute_hysteresis_pairs,
    extract_storm_events,
)

__all__ = [
    "compute_monthly_water_balance",
    "compute_fdc",
    "compute_hysteresis_pairs",
    "extract_storm_events",
]
