"""Scenario configuration: dataclass + YAML loader.

The YAML file declares one or more DHSVM scenarios. Each scenario knows
where its outputs live and what filename prefix DHSVM used. The
``Scenario`` class also exposes convenience properties for the standard
output filenames so readers don't hardcode the suffix strings.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterator

import yaml


# ---------------------------------------------------------------------
# Standard DHSVM output suffixes (without the file prefix).
# Centralized here so readers/tests can refer to them by symbolic name.
# ---------------------------------------------------------------------
DHSVM_OUTPUT_SUFFIXES: dict[str, str] = {
    "aggregated":        "Aggregated.Values",
    "saturation_extent": "saturation_extent.txt",
    "streamflow_only":   "Streamflow.Only",
    "stream_flow":       "Stream.Flow",
    "mass_balance":      "Mass.Balance",
    "mass_final":        "Mass.Final.Balance",
    "table_depth_map":   "Map.Soil.TableDepth.bin",
}


@dataclass
class Scenario:
    """One DHSVM run: paths + grid info."""
    name: str
    basin: str
    depth: str
    output_dir: Path
    prefix: str
    ny: int
    nx: int

    def output_path(self, kind: str) -> Path:
        """Build the absolute path to one DHSVM output file.

        Parameters
        ----------
        kind : str
            One of the keys in ``DHSVM_OUTPUT_SUFFIXES``.

        Returns
        -------
        Path
            Absolute path. NOT verified to exist (callers may want to
            check separately, e.g. for stub scenarios in tests).
        """
        if kind not in DHSVM_OUTPUT_SUFFIXES:
            valid = sorted(DHSVM_OUTPUT_SUFFIXES.keys())
            raise KeyError(f"Unknown output kind '{kind}'. Valid: {valid}")
        suffix = DHSVM_OUTPUT_SUFFIXES[kind]
        return self.output_dir / f"{self.prefix}{suffix}"

    @property
    def n_active_cells_expected(self) -> int:
        """Total cell count in the rectangular grid (active + inactive).

        Useful for reshaping flat float32 binaries.
        """
        return self.ny * self.nx


@dataclass
class ScenarioSet:
    """A collection of scenarios, indexable by name."""
    project_root: Path
    scenarios: dict[str, Scenario] = field(default_factory=dict)

    def __iter__(self) -> Iterator[Scenario]:
        return iter(self.scenarios.values())

    def __len__(self) -> int:
        return len(self.scenarios)

    def __getitem__(self, name: str) -> Scenario:
        if name not in self.scenarios:
            valid = sorted(self.scenarios.keys())
            raise KeyError(f"No scenario named '{name}'. Valid: {valid}")
        return self.scenarios[name]

    def names(self) -> list[str]:
        return sorted(self.scenarios.keys())


def load_scenarios(yaml_path: Path | str,
                   project_root: Path | str | None = None) -> ScenarioSet:
    """Load scenarios from a YAML config file.

    Parameters
    ----------
    yaml_path : Path or str
        Path to the YAML config (e.g. ``SEED/scenarios.yaml``).
    project_root : Path or str, optional
        If given, overrides the ``project_root`` declared inside the YAML.
        Useful for testing or for moving the project around.

    Returns
    -------
    ScenarioSet
    """
    yaml_path = Path(yaml_path)
    if not yaml_path.exists():
        raise FileNotFoundError(f"scenarios.yaml not found: {yaml_path}")
    with yaml_path.open() as f:
        data = yaml.safe_load(f)

    root = Path(project_root) if project_root else Path(data["project_root"])

    scenarios: dict[str, Scenario] = {}
    for name, cfg in data.get("scenarios", {}).items():
        out_dir = root / cfg["output_dir"]
        scenarios[name] = Scenario(
            name=name,
            basin=cfg["basin"],
            depth=cfg["depth"],
            output_dir=out_dir,
            prefix=cfg["prefix"],
            ny=int(cfg["grid"]["ny"]),
            nx=int(cfg["grid"]["nx"]),
        )

    return ScenarioSet(project_root=root, scenarios=scenarios)
