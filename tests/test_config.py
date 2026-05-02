"""Tests for config: Scenario, ScenarioSet, load_scenarios."""
from pathlib import Path
import pytest

from hydroterrain.config import (
    Scenario,
    ScenarioSet,
    load_scenarios,
    DHSVM_OUTPUT_SUFFIXES,
)


class TestScenario:

    def test_output_path_for_aggregated(self, tmp_path):
        scn = Scenario(
            name="DEMO", basin="X", depth="variable",
            output_dir=tmp_path / "runs/DEMO", prefix="DEMO_S",
            ny=10, nx=12,
        )
        p = scn.output_path("aggregated")
        assert p == tmp_path / "runs/DEMO" / "DEMO_SAggregated.Values"

    def test_output_path_for_table_depth_map(self, tmp_path):
        scn = Scenario(
            name="DEMO", basin="X", depth="variable",
            output_dir=tmp_path / "runs/DEMO", prefix="DEMO_S",
            ny=10, nx=12,
        )
        p = scn.output_path("table_depth_map")
        assert p.name == "DEMO_SMap.Soil.TableDepth.bin"

    def test_unknown_kind_raises_keyerror(self, tmp_path):
        scn = Scenario(
            name="DEMO", basin="X", depth="variable",
            output_dir=tmp_path, prefix="X", ny=10, nx=12,
        )
        with pytest.raises(KeyError, match="Unknown output kind"):
            scn.output_path("not_a_real_kind")

    def test_n_active_cells_expected(self):
        scn = Scenario(
            name="DEMO", basin="X", depth="variable",
            output_dir=Path("."), prefix="X", ny=10, nx=12,
        )
        assert scn.n_active_cells_expected == 120


class TestLoadScenarios:

    def test_load_returns_scenarioset(self, mini_project):
        s = load_scenarios(mini_project)
        assert isinstance(s, ScenarioSet)

    def test_loaded_scenario_attributes(self, mini_project):
        s = load_scenarios(mini_project)
        assert "TEST" in s.scenarios
        scn = s["TEST"]
        assert scn.name == "TEST"
        assert scn.basin == "TST"
        assert scn.depth == "variable"
        assert scn.ny == 5
        assert scn.nx == 4

    def test_loaded_scenario_paths_are_absolute(self, mini_project):
        s = load_scenarios(mini_project)
        scn = s["TEST"]
        assert scn.output_dir.is_absolute()

    def test_iterating_scenarioset(self, mini_project):
        s = load_scenarios(mini_project)
        names = [scn.name for scn in s]
        assert names == ["TEST"]

    def test_unknown_scenario_raises(self, mini_project):
        s = load_scenarios(mini_project)
        with pytest.raises(KeyError, match="No scenario named"):
            _ = s["DOES_NOT_EXIST"]

    def test_missing_yaml_raises_filenotfound(self, tmp_path):
        with pytest.raises(FileNotFoundError):
            load_scenarios(tmp_path / "nonexistent.yaml")


class TestStandardSuffixes:
    """Sanity checks on the suffix registry — guards against accidental edits."""

    def test_seven_suffixes_registered(self):
        assert len(DHSVM_OUTPUT_SUFFIXES) == 7

    def test_table_depth_map_suffix_correct(self):
        assert DHSVM_OUTPUT_SUFFIXES["table_depth_map"] == "Map.Soil.TableDepth.bin"
