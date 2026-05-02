# HydroTerrain

A Python toolkit for post-processing DHSVM (Distributed Hydrology Soil Vegetation Model) outputs at the level of internal hydrologic state, not just outlet discharge. Built as the final project for CEE 690 (Software Engineering for Spatial Data Analysis), Duke, Spring 2026.

## What it does

DHSVM writes its outputs as a heterogeneous mix of dated text tables, fixed-width logs, and headerless binary cubes. HydroTerrain wraps the file-format quirks behind tested reader classes and assembles four diagnostic views from them: monthly water balance, flow duration curves, storage--discharge hysteresis, and per-cell saturation frequency.

It was built around a specific question: do internal hydrologic states (saturation extent, water-table depth, storage--discharge dynamics) distinguish between two soil-depth treatments — a uniform 2 m column and a PNNL terrain-coevolved depth field — even when the outlet flow duration curves don't? The toolkit answers that question for one paired Southern Appalachian basin set, but the same diagnostic pipeline applies to any DHSVM scenario comparison.

## Install and run

```bash
git clone https://github.com/waveletswave/HydroTerrain.git
cd HydroTerrain
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[dev,hpc]"
python -m pytest        # 75 tests, ~2 s
```

The CLI exposes four subcommands:

```bash
python -m hydroterrain inspect       --scenario AR_unif
python -m hydroterrain compare       --scenario-unif AR_unif --scenario-var AR_var
python -m hydroterrain spatial-map   --scenario-unif AR_unif --scenario-var AR_var
python -m hydroterrain soildepth-map --path-unif <…> --path-var <…> \
                                     --basin-from-scenario AR_var
```

All three invocation styles work: `python -m hydroterrain ...`, `python -m hydroterrain.cli ...`, and the installed console script `hydroterrain ...`.

Scenarios are declared in `scenarios.yaml`. No paths are hardcoded in source — adding a new scenario is a YAML edit, not a code change.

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
```

## Layout

```
hydroterrain/        the package
  io/                three text readers + binary cube reader + soil-depth reader
  diagnostics/       water balance, FDC, storage-discharge hysteresis
  spatial/           saturation-frequency reduction (3 equivalent kernels)
  figures/           4-panel comparison, 3-panel spatial map, soil-depth map
  cli.py             argparse subcommands
  config.py          Scenario dataclass + YAML loader
tests/               75 pytest cases across 6 modules, all synthetic fixtures
benchmarks/          saturation-frequency kernel benchmark + JSON results
slurm/               SLURM batch script for Duke Compute Cluster
runs/                DHSVM outputs for the four scenarios in this study
runs_setup/          DHSVM .dhs configs + run script
figures/             generated figures (PNG)
scenarios.yaml       declarative scenario registry
pyproject.toml       v0.4.0, optional [dev] and [hpc] extras
```

## Tests

```bash
python -m pytest
```

All 75 tests pass on a clean checkout. The suite is built around synthetic fixtures (`tmp_path` plus hand-built numpy arrays) so it runs identically without access to real DHSVM outputs.

The most important property tested: the three saturation-frequency implementations (naive Python loop, vectorized NumPy, Numba `@njit(parallel=True)`) produce numerically identical output under random inputs. This equivalence is what licenses the benchmark numbers below.

## Performance

The saturation-frequency reduction is the only computationally significant operation. Three implementations share signatures and a runtime dispatcher selects among them; the dispatcher falls back to the NumPy implementation if Numba is not installed.

Best-of-three timings on Apple Silicon, 8 threads, JIT-cached:

| Workload                           | numpy   | numba   | speedup |
| ---------------------------------- | ------- | ------- | ------- |
| small  (T=12,    55×72,   0.2 MB) | 0.05 ms | 0.03 ms | 1.65×  |
| medium (T=10000, 55×72,   158 MB) | 33 ms   | 18 ms   | 1.81×  |
| large  (T=5000,  200×300, 1.2 GB) | 265 ms  | 92 ms   | 2.88×  |

The naive Python loop is \~123× slower than NumPy on the medium workload. The dominant gain is vectorization, not parallelism; Numba adds a further 1.6–2.9× depending on cube size, which grows as the per-thread workload amortizes the cost of spawning threads.

## Cluster

```bash
sbatch slurm/spatial_maps.sh
```

Provisions 8 CPUs, exports `NUMBA_NUM_THREADS=$SLURM_CPUS_PER_TASK`, and runs `spatial-map` for both basins.

## Companion repository

DHSVM input preparation (DEM → stream network → binary inputs) lives in a sibling repository: [https://github.com/waveletswave/DHSVM\_Stream\_Toolkit\_ThatWorks](https://github.com/waveletswave/DHSVM_Stream_Toolkit_ThatWorks). That repository is being migrated from a QGIS Python Console workflow to a HPC-deployable standalone CLI; details are in its `MIGRATION_LOG.md`.

## License

MIT. DHSVM is from PNNL; underlying physics from Wigmosta, Vail, & Lettenmaier (1994).
