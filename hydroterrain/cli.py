"""Command-line interface for HydroTerrain.

Subcommands
-----------
  inspect        : Read all output files for one scenario, print a summary.
  compare        : 4-panel uniform-vs-variable time-series comparison.
  spatial-map    : 3-panel spatial saturation-frequency map (model output).
  soildepth-map  : 3-panel soil-depth INPUT comparison (uniform vs variable).

Recommended invocation::

    python -m hydroterrain <subcommand> ...
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from hydroterrain.config import load_scenarios
from hydroterrain.diagnostics import compute_monthly_water_balance
from hydroterrain.figures import (
    make_scenario_comparison_figure,
    make_spatial_saturation_figure,
    make_soildepth_comparison_figure,
)
from hydroterrain.io.spatial import TableDepthMapReader
from hydroterrain.io.timeseries import (
    AggregatedValuesReader,
    SaturationExtentReader,
    StreamflowReader,
)


# --------------------------------------------------------------------- #
# inspect
# --------------------------------------------------------------------- #
def cmd_inspect(args: argparse.Namespace) -> int:
    yaml_path = Path(args.config).expanduser().resolve()
    scenarios = load_scenarios(yaml_path, project_root=args.project_root)

    if args.scenario not in scenarios.scenarios:
        print(f"ERROR: scenario '{args.scenario}' not in YAML.\n"
              f"Available: {scenarios.names()}", file=sys.stderr)
        return 2

    scn = scenarios[args.scenario]
    print(f"Scenario:    {scn.name}")
    print(f"Basin:       {scn.basin}    Grid: {scn.ny} x {scn.nx}")
    print(f"Soil depth:  {scn.depth}")
    print(f"Output dir:  {scn.output_dir}")
    print(f"Prefix:      {scn.prefix}")
    print()
    rc = 0

    p = scn.output_path("aggregated")
    print("--- Aggregated.Values ---")
    if not p.exists():
        print(f"  NOT FOUND: {p}"); rc = 1
    else:
        df = AggregatedValuesReader(p).load()
        print(f"  Path:     {p}")
        print(f"  Shape:    {df.shape[0]:,} rows x {df.shape[1]} cols")
        print(f"  Range:    {df.index.min()}  ->  {df.index.max()}")
        print(f"  Sample:   Precip range = "
              f"[{df['Precip(m)'].min():.6f}, {df['Precip(m)'].max():.6f}] m")
        print(f"            TotalET range = "
              f"[{df['TotalET'].min():.6f}, {df['TotalET'].max():.6f}]")
    print()

    p = scn.output_path("saturation_extent")
    print("--- saturation_extent.txt ---")
    if not p.exists():
        print(f"  NOT FOUND: {p}"); rc = 1
    else:
        s = SaturationExtentReader(p).load()
        print(f"  Path:     {p}")
        print(f"  Length:   {len(s):,} timesteps")
        print(f"  Range:    {s.index.min()}  ->  {s.index.max()}")
        print(f"  Stats:    min={s.min():.4f}%  mean={s.mean():.4f}%  "
              f"max={s.max():.4f}%")
    print()

    p = scn.output_path("stream_flow")
    print("--- Stream.Flow ---")
    if not p.exists():
        print(f"  NOT FOUND: {p}"); rc = 1
    else:
        df = StreamflowReader(p).load()
        print(f"  Path:     {p}")
        print(f"  Shape:    {df.shape[0]:,} rows x {df.shape[1]} cols")
        print(f"  Range:    {df.index.min()}  ->  {df.index.max()}")
        for col in df.columns:
            v = df[col]
            print(f"  {col}: min={v.min():12.3g}  max={v.max():12.3g}  "
                  f"mean={v.mean():12.3g}")
    print()

    p = scn.output_path("table_depth_map")
    print("--- Map.Soil.TableDepth.bin ---")
    if not p.exists():
        print(f"  NOT FOUND: {p}"); rc = 1
    else:
        rdr = TableDepthMapReader(p, ny=scn.ny, nx=scn.nx)
        cube = rdr.load()
        mask = rdr.active_mask()
        active_n = int(mask.sum())
        print(f"  Path:        {p}")
        print(f"  Shape:       {cube.shape}  dtype={cube.dtype}")
        print(f"  Timesteps:   {cube.shape[0]}")
        print(f"  Active cells: {active_n} / {scn.ny * scn.nx}")
        active = cube[:, mask]
        print(f"  WT depth (active cells, all timesteps):")
        print(f"    min={active.min():.4f}  max={active.max():.4f}  "
              f"mean={active.mean():.4f} m")
    print()
    if rc == 0:
        print("OK: all 4 output kinds present and parseable.")
    else:
        print("WARNING: some files missing. Did all DHSVM runs succeed?")
    return rc


# --------------------------------------------------------------------- #
# compare
# --------------------------------------------------------------------- #
def cmd_compare(args: argparse.Namespace) -> int:
    yaml_path = Path(args.config).expanduser().resolve()
    scenarios = load_scenarios(yaml_path, project_root=args.project_root)
    for name in (args.scenario_unif, args.scenario_var):
        if name not in scenarios.scenarios:
            print(f"ERROR: scenario '{name}' not in YAML.\n"
                  f"Available: {scenarios.names()}", file=sys.stderr)
            return 2

    scn_u = scenarios[args.scenario_unif]
    scn_v = scenarios[args.scenario_var]
    print(f"Comparing scenarios:")
    print(f"  uniform  : {scn_u.name}  ({scn_u.depth})")
    print(f"  variable : {scn_v.name}  ({scn_v.depth})")
    print(f"  flow_col : {args.flow_col}")
    print(f"Output figure: {args.output}")

    for scn in (scn_u, scn_v):
        agg = AggregatedValuesReader(scn.output_path("aggregated")).load()
        wb = compute_monthly_water_balance(agg)
        mu = wb.mean()
        print(f"\n  {scn.name} monthly means: "
              f"P={mu['P_mm']:.1f} mm  ET={mu['ET_mm']:.1f} mm  "
              f"Q_excess={mu['Q_mm']:.1f} mm  ratio={mu['runoff_ratio']:.3f}")

    out = make_scenario_comparison_figure(
        scn_u, scn_v, out_path=args.output, flow_col=args.flow_col,
    )
    print(f"\nSaved: {out}")
    return 0


# --------------------------------------------------------------------- #
# spatial-map
# --------------------------------------------------------------------- #
def cmd_spatial_map(args: argparse.Namespace) -> int:
    yaml_path = Path(args.config).expanduser().resolve()
    scenarios = load_scenarios(yaml_path, project_root=args.project_root)
    for name in (args.scenario_unif, args.scenario_var):
        if name not in scenarios.scenarios:
            print(f"ERROR: scenario '{name}' not in YAML.\n"
                  f"Available: {scenarios.names()}", file=sys.stderr)
            return 2

    scn_u = scenarios[args.scenario_unif]
    scn_v = scenarios[args.scenario_var]

    if scn_u.basin != scn_v.basin:
        print(f"WARNING: scenarios are different basins "
              f"({scn_u.basin} vs {scn_v.basin}); "
              f"the spatial diff panel may be meaningless.", file=sys.stderr)

    print(f"Spatial saturation map:")
    print(f"  uniform  : {scn_u.name}  grid {scn_u.ny}x{scn_u.nx}")
    print(f"  variable : {scn_v.name}  grid {scn_v.ny}x{scn_v.nx}")
    print(f"  threshold: {args.threshold} m")
    print(f"  output:    {args.output}")

    from hydroterrain.spatial import numba_available
    print(f"  HPC kernel: numba={numba_available()}")

    out = make_spatial_saturation_figure(
        scn_u, scn_v, out_path=args.output, threshold=args.threshold,
    )
    print(f"\nSaved: {out}")
    return 0


# --------------------------------------------------------------------- #
# soildepth-map (NEW)
# --------------------------------------------------------------------- #
def cmd_soildepth_map(args: argparse.Namespace) -> int:
    """Generate the 3-panel soil-depth INPUT comparison figure.

    Soil-depth files are model *inputs*, not outputs, so this command
    takes file paths directly rather than scenario names. Optionally a
    scenario name can be passed via ``--basin-from-scenario`` to pull
    grid dimensions from scenarios.yaml.
    """
    # Resolve grid dimensions
    ny, nx = args.ny, args.nx
    basin_label = args.basin_label

    if args.basin_from_scenario:
        yaml_path = Path(args.config).expanduser().resolve()
        scenarios = load_scenarios(yaml_path, project_root=args.project_root)
        if args.basin_from_scenario not in scenarios.scenarios:
            print(f"ERROR: scenario '{args.basin_from_scenario}' not in YAML.\n"
                  f"Available: {scenarios.names()}", file=sys.stderr)
            return 2
        scn = scenarios[args.basin_from_scenario]
        ny, nx = scn.ny, scn.nx
        if not basin_label:
            basin_label = scn.basin

    if ny is None or nx is None:
        print("ERROR: must provide --ny and --nx, or --basin-from-scenario.",
              file=sys.stderr)
        return 2

    print(f"Soil-depth comparison:")
    print(f"  uniform  file: {args.path_unif}")
    print(f"  variable file: {args.path_var}")
    print(f"  grid: {ny} x {nx}")
    print(f"  basin label: {basin_label or '(none)'}")
    print(f"  sentinel: {args.sentinel}")
    print(f"  output: {args.output}")

    out = make_soildepth_comparison_figure(
        path_uniform=args.path_unif,
        path_variable=args.path_var,
        ny=ny, nx=nx,
        out_path=args.output,
        basin_label=basin_label or "",
        sentinel=args.sentinel,
    )
    print(f"\nSaved: {out}")
    return 0


# --------------------------------------------------------------------- #
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="hydroterrain",
        description="Diagnostic toolkit for DHSVM outputs.",
    )
    parser.add_argument("--config", default="scenarios.yaml",
                        help="Path to scenarios YAML config.")
    parser.add_argument("--project-root", default=None,
                        help="Override the project_root declared in the YAML.")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_ins = sub.add_parser("inspect", help="Inspect one scenario's output files.")
    p_ins.add_argument("--scenario", required=True)
    p_ins.set_defaults(func=cmd_inspect)

    p_cmp = sub.add_parser("compare",
        help="4-panel uniform-vs-variable time-series comparison figure.")
    p_cmp.add_argument("--scenario-unif", required=True)
    p_cmp.add_argument("--scenario-var", required=True)
    p_cmp.add_argument("--output", required=True)
    p_cmp.add_argument("--flow-col", default="Q1")
    p_cmp.set_defaults(func=cmd_compare)

    p_sp = sub.add_parser("spatial-map",
        help="3-panel spatial saturation-frequency map comparison.")
    p_sp.add_argument("--scenario-unif", required=True)
    p_sp.add_argument("--scenario-var", required=True)
    p_sp.add_argument("--output", required=True)
    p_sp.add_argument("--threshold", type=float, default=0.05,
        help="WT depth (m) below which a cell is 'saturated'. Default 0.05.")
    p_sp.set_defaults(func=cmd_spatial_map)

    p_sd = sub.add_parser("soildepth-map",
        help="3-panel soil-depth INPUT comparison (uniform vs variable).")
    p_sd.add_argument("--path-unif", required=True,
        help="Path to soildepth_uniform_*.bin")
    p_sd.add_argument("--path-var", required=True,
        help="Path to soildepth.bin (variable, PNNL coevolution)")
    p_sd.add_argument("--output", required=True)
    p_sd.add_argument("--ny", type=int, default=None,
        help="Grid rows (or use --basin-from-scenario)")
    p_sd.add_argument("--nx", type=int, default=None,
        help="Grid columns (or use --basin-from-scenario)")
    p_sd.add_argument("--basin-from-scenario", default=None,
        help="Pull NY/NX from this scenario name in scenarios.yaml.")
    p_sd.add_argument("--basin-label", default=None,
        help="Title-bar label, e.g. 'AR' or 'CA'.")
    p_sd.add_argument("--sentinel", type=float, default=-9999.0,
        help="Outside-basin sentinel value. Default -9999.0.")
    p_sd.set_defaults(func=cmd_soildepth_map)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
