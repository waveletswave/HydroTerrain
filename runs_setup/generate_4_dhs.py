"""Generate 4 ready-to-run .dhs files for the course project sprint.

Inputs (read from /mnt/user-data/uploads/):
  - 0416_S4h_TEST.dhs        (AR baseline, already uses variable soildepth)
  - CA_prefire_S4h_TEST.dhs  (CA baseline, already uses variable soildepth)

Outputs (written to /home/claude/runs_dhs/):
  - AR_unif.dhs   ← AR + uniform 2.0m soil depth
  - AR_var.dhs    ← AR + variable soil depth (PNNL-formula)
  - CA_unif.dhs   ← CA + uniform 2.0m soil depth
  - CA_var.dhs    ← CA + variable soil depth (PNNL-formula)

All 4 .dhs files will:
  1. Output to .../TestCase/runs_course/<scenario>/<scenario>
  2. Dump 12 monthly water-table-depth maps for 2017 (mid-period, post-spinup)
  3. Use consistent file prefixes matching the scenario name
"""

from pathlib import Path

UPLOADS = Path("/mnt/user-data/uploads")
OUT_DIR = Path("/home/claude/runs_dhs")

# Mac-side base path for runs_course/ output parent
RUNS_PARENT = "/Users/benthosyy/Desktop/CodeBits/DHSVM-PNNL-2025/TestCase/runs_course"

# Soil depth file paths on the user's Mac
SOILDEPTH_PATHS = {
    "AR_unif": "/Users/benthosyy/Desktop/CreateStreamNetwork_PythonV/DEM_AR_0406/DHSVM_input_binaries/soildepth_uniform_2.0m.bin",
    "AR_var":  "/Users/benthosyy/Desktop/CreateStreamNetwork_PythonV/DEM_AR_0406/DHSVM_input_binaries/soildepth.bin",
    "CA_unif": "/Users/benthosyy/Desktop/CreateStreamNetwork_PythonV/DEM_CA_0406/DHSVM_input_binaries/soildepth_uniform_2.0m.bin",
    "CA_var":  "/Users/benthosyy/Desktop/CreateStreamNetwork_PythonV/DEM_CA_0406/DHSVM_input_binaries/soildepth.bin",
}

# Map dump configuration: 12 monthly dumps in 2017 (mid-period, fully spun-up)
MAP_DUMP_BLOCK = """################ PIXEL DUMPS ###################################################
Number of Output Pixels = 0

################ MODEL STATE ###################################################
Number of Model States = 0

################ MODEL MAPS ####################################################
# 12 monthly dumps of water-table depth in 2017 (year 2 of 3-year simulation,
# fully equilibrated past spin-up). Variable 503 = Soil.TableDepth (meters).
Number of Map Variables = 1
Map Variable 1 = 503
Map Layer 1 = 1
Number of Maps 1 = 12
Map Date 1 1 = 01/15/2017-00
Map Date 2 1 = 02/15/2017-00
Map Date 3 1 = 03/15/2017-00
Map Date 4 1 = 04/15/2017-00
Map Date 5 1 = 05/15/2017-00
Map Date 6 1 = 06/15/2017-00
Map Date 7 1 = 07/15/2017-00
Map Date 8 1 = 08/15/2017-00
Map Date 9 1 = 09/15/2017-00
Map Date 10 1 = 10/15/2017-00
Map Date 11 1 = 11/15/2017-00
Map Date 12 1 = 12/15/2017-00

################ MODEL IMAGES ##################################################
Number of Image Variables = 0

################ GRAPHIC IMAGES ################################################
Number of Graphics = 0
"""


def patch_dhs(baseline_path: Path, scenario_name: str, soildepth_path: str) -> str:
    """Read baseline .dhs, swap output dir + soil depth + OUTPUT block, return new text."""
    with baseline_path.open() as f:
        text = f.read()

    # 1. Replace Output Directory line (matches both AR and CA baselines)
    new_outdir = f"{RUNS_PARENT}/{scenario_name}/{scenario_name}"
    out = []
    replaced_outdir = False
    replaced_soildepth = False
    for line in text.splitlines(keepends=True):
        # Match "Output Directory = ..." (anchored, must start with "Output Directory")
        stripped = line.lstrip()
        if stripped.startswith("Output Directory") and "=" in stripped:
            out.append(f"Output Directory = {new_outdir}\n")
            replaced_outdir = True
            continue
        # Match "Soil Depth File = ..." (anchored)
        if stripped.startswith("Soil Depth File") and "=" in stripped:
            out.append(f"Soil Depth File      = {soildepth_path}\n")
            replaced_soildepth = True
            continue
        out.append(line)
    text = "".join(out)
    assert replaced_outdir,    f"Did not find 'Output Directory =' line in {baseline_path.name}"
    assert replaced_soildepth, f"Did not find 'Soil Depth File =' line in {baseline_path.name}"

    # 2. Truncate everything after "[OUTPUT]" line through any existing PIXEL DUMPS / MAP DUMPS
    #    We keep the [OUTPUT] header + Output Directory + Initial State Directory,
    #    and replace from "################ PIXEL DUMPS" onwards with our standardized block.
    pixel_dumps_marker = "################ PIXEL DUMPS"
    idx = text.find(pixel_dumps_marker)
    if idx == -1:
        # Append our block at the end (CA baseline has the marker but nothing after,
        # so this branch shouldn't trigger; but be safe)
        text = text.rstrip() + "\n\n" + MAP_DUMP_BLOCK
    else:
        text = text[:idx] + MAP_DUMP_BLOCK

    return text


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)

    plan = [
        # (output filename, baseline file, scenario name)
        ("AR_unif.dhs", "0416_S4h_TEST.dhs",       "AR_unif"),
        ("AR_var.dhs",  "0416_S4h_TEST.dhs",       "AR_var"),
        ("CA_unif.dhs", "CA_prefire_S4h_TEST.dhs", "CA_unif"),
        ("CA_var.dhs",  "CA_prefire_S4h_TEST.dhs", "CA_var"),
    ]

    print(f"{'Output':15s} {'Baseline':30s} {'SoilDepth':20s}  Size(KB)")
    print("-" * 80)
    for outname, baseline_name, scenario in plan:
        baseline_path = UPLOADS / baseline_name
        soildepth = SOILDEPTH_PATHS[scenario]
        text = patch_dhs(baseline_path, scenario, soildepth)
        out_path = OUT_DIR / outname
        out_path.write_text(text)
        kind = "uniform_2m" if "unif" in scenario else "variable"
        print(f"{outname:15s} {baseline_name:30s} {kind:20s}  {out_path.stat().st_size / 1024:.1f}")

    # Quick sanity: verify each generated file has the expected fields set correctly
    print("\nSanity check (grep on generated files):")
    print("-" * 80)
    import re
    for outname, _, scenario in plan:
        out_path = OUT_DIR / outname
        text = out_path.read_text()
        # Find the relevant fields
        outdir_match = re.search(r"^Output Directory\s*=\s*(.+)$", text, re.MULTILINE)
        soil_match = re.search(r"^Soil Depth File\s*=\s*(.+)$", text, re.MULTILINE)
        nmap_match = re.search(r"^Number of Map Variables\s*=\s*(\d+)", text, re.MULTILINE)
        nmaps_match = re.search(r"^Number of Maps 1\s*=\s*(\d+)", text, re.MULTILINE)

        print(f"\n{outname}:")
        print(f"  Output Directory: {outdir_match.group(1) if outdir_match else 'NOT FOUND'}")
        print(f"  Soil Depth File:  {soil_match.group(1) if soil_match else 'NOT FOUND'}")
        print(f"  N Map Variables:  {nmap_match.group(1) if nmap_match else 'NOT FOUND'}")
        print(f"  N Maps for Var 1: {nmaps_match.group(1) if nmaps_match else 'NOT FOUND'}")


if __name__ == "__main__":
    main()
