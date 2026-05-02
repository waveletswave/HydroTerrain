# HydroTerrain

**Diagnostic toolkit for DHSVM hydrologic outputs.**
Built for CEE 690 (Software Engineering for Spatial Data Analysis), Spring 2026.

[![tests](https://img.shields.io/badge/tests-66%20passing-green)](#tests)
[![python](https://img.shields.io/badge/python-3.10%2B-blue)]()
[![hpc](https://img.shields.io/badge/HPC-Numba%20parallel-orange)](#performance)

---

## What it does

Reads DHSVM time-series and spatial-map outputs and produces VSA-style
hydrologic diagnostics: water-balance partitioning, flow-duration
curves, storage-discharge hysteresis, and per-cell saturation-frequency
maps. Originally built to investigate the *terrain-signal recovery*
puzzle from
[the April 4 report](Resolving_Terrain_Mismatch_Song_2026_04_04.pdf):
why does outlet discharge not distinguish uniform-2m from variable
soil depth, even though internal hydrologic states clearly do?

## Quick start

```bash
git clone <repo>
cd SEED
python3 -m venv .venv && source .venv/bin/activate

pip install -e ".[dev,hpc]"
python -m pytest                       # 66 tests, ~3.5 s

# Generate the 4-panel time-series comparison
python -m hydroterrain compare \
    --scenario-unif AR_unif --scenario-var AR_var \
    --output figures/AR_comparison.png

# Generate the 3-panel spatial saturation-frequency map
python -m hydroterrain spatial-map \
    --scenario-unif AR_unif --scenario-var AR_var \
    --output figures/AR_spatial_freq.png

# Compare soil-depth INPUT maps (uniform vs PNNL-coevolved)
python -m hydroterrain soildepth-map \
    --path-unif /path/to/soildepth_uniform_2.0m.bin \
    --path-var  /path/to/soildepth.bin \
    --basin-from-scenario AR_var \
    --output figures/AR_soildepth.png

# Run the HPC kernel benchmark
python -m benchmarks.bench_saturation_freq
```

## CLI subcommands

| Command | What it does |
|---|---|
| `inspect` | Dump summary stats for one scenario (path validation, range, sample values). |
| `compare` | 4-panel time-series figure: FDC, hysteresis, saturation extent, water balance. |
| `spatial-map` | 3-panel spatial figure: uniform freq, variable freq, difference map. |
| `soildepth-map` | 3-panel comparison of soil-depth INPUTS (uniform vs PNNL-coevolved). |

Both invocation styles work:

```bash
python -m hydroterrain inspect --scenario AR_unif      # ← preferred
python -m hydroterrain.cli inspect --scenario AR_unif  # ← also fine
hydroterrain inspect --scenario AR_unif                # ← console script
```

## Configuration

Scenarios are declared in `scenarios.yaml`:

```yaml
project_root: /Users/.../SEED
scenarios:
  AR_unif:
    basin: AR
    depth: uniform_2m
    output_dir: runs/AR_unif
    prefix: AR_Sunif
    grid: {ny: 55, nx: 72}
  AR_var:
    basin: AR
    depth: variable
    output_dir: runs/AR_var
    prefix: AR_Svar
    grid: {ny: 55, nx: 72}
  ...
```

No paths are hardcoded in source — adding a new scenario is a YAML
edit, not a code change.

## Project layout

```
SEED/
├── hydroterrain/
│   ├── config.py              Scenario dataclass + YAML loader
│   ├── cli.py                 inspect / compare / spatial-map subcommands
│   ├── __main__.py            python -m hydroterrain entry point
│   ├── io/
│   │   ├── timeseries.py      Aggregated, saturation, Stream.Flow
│   │   └── spatial.py         Map.Soil.TableDepth.bin reader
│   ├── diagnostics/
│   │   ├── water_balance.py   Monthly P/ET/Q + runoff ratio
│   │   ├── fdc.py             Empirical flow duration curve
│   │   └── hysteresis.py      Storage-discharge pairs + storm extraction
│   ├── spatial/
│   │   └── saturation_freq.py 3 equivalent kernels: loop, numpy, numba
│   └── figures/
│       ├── comparison.py      4-panel time-series figure
│       ├── spatial_map.py     3-panel spatial figure
│       └── obs_comparison.py  STUB: post-course manuscript work
├── tests/                     66 pytest tests, 5 modules
├── benchmarks/                bench_saturation_freq.py + results.json
├── slurm/                     spatial_maps.sh (DCC deployment)
├── docs/
│   ├── profiling_note.md      HPC story for the report
│   ├── REPORT_outline.md      Final report scaffold
│   └── source/                Sphinx config (optional)
├── runs/                      DHSVM outputs (4 scenarios)
├── runs_setup/                DHSVM .dhs configs + run_all.sh
├── scenarios.yaml             Declarative scenario config
└── pyproject.toml             v0.3.0 + [dev] + [hpc] extras
```

## Tests

```bash
python -m pytest
```

| Module | Count | Coverage |
|---|---|---|
| `test_config.py` | 12 | Scenario dataclass + YAML loader |
| `test_io_timeseries.py` | 13 | Three text-format readers, date parsing |
| `test_io_spatial.py` | 8 | Binary map reader, mask, grid mismatch |
| `test_diagnostics.py` | 16 | Water balance, FDC, hysteresis, storms |
| `test_spatial.py` | 17 | Kernel correctness + cross-impl equivalence |
| **Total** | **66** | |

All tests use synthetic fixtures — none depends on real DHSVM outputs
being present, which makes the suite portable across machines and CI.

## Performance

The saturation-frequency kernel is the only computationally intensive
operation. Three equivalent implementations are provided
(verified by `tests/test_spatial.py`):

| Implementation | Use case |
|---|---|
| `compute_saturation_frequency_pure_numpy` | default, fastest for small cubes |
| `compute_saturation_frequency_numba` | `@njit(parallel=True)`, scales with workload |
| `compute_saturation_frequency_loop_python` | benchmark baseline only |

Measured on Apple Silicon, 8 threads (best of 3 trials, JIT-cached):

| Workload | Cube size | numpy | numba | speedup |
|---|---|---|---|---|
| small (T=12, 55×72) | 0.2 MB | 0.05 ms | 0.03 ms | 1.65× |
| medium (T=10 000, 55×72) | 158 MB | 33 ms | 18 ms | 1.81× |
| large (T=5 000, 200×300) | 1.2 GB | 265 ms | 92 ms | **2.88×** |

vs. naive Python loop on the medium workload: **122.9× slower than
numpy**, **~225× slower than numba**. Full analysis in
[`docs/profiling_note.md`](docs/profiling_note.md).

## DCC deployment

```bash
sbatch slurm/spatial_maps.sh
```

The SLURM script provisions 8 CPUs, exports `NUMBA_NUM_THREADS`,
and runs both spatial-map generation + benchmark on the cluster.

## Future work (post-course, manuscript phase)

API stubs are already in place for:

1. **Observed-vs-simulated FDC overlay** — `figures/obs_comparison.py`
2. **Burn-severity zonal stats** — extension to `spatial/`
3. **TWI-based independent reference** for saturation patterns
4. **Multi-threshold spatial diagnostic** (z ≤ 0.05, 0.5, 1.0 m)

See `figures/obs_comparison.py` docstring for the planned API.

## License

MIT. DHSVM is from PNNL; underlying physics from Wigmosta et al. (1994).
