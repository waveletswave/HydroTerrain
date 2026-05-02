# Final Report Outline — HydroTerrain

**Course**: CEE 690 — Software Engineering for Spatial Data Analysis
**Author**: Yiyun Song
**Term**: Spring 2026

This outline tells you what each section should say, what evidence to
include, and roughly how long the section should be. Every claim that
needs supporting numbers references where to find them in the
toolkit's outputs.

---

## Section 1 — Project framing (~½ page)

**One paragraph: what the toolkit is and why.**

> HydroTerrain is a Python package for diagnosing DHSVM hydrologic
> outputs across scenarios. It was built to investigate how the
> "vanishing terrain signal" in distributed hydrologic models —
> documented in our April 4 report — propagates through internal
> basin states (saturation extent, water-table depth, storage)
> rather than only through outlet discharge. Comparing the same
> basin under uniform-2m vs. variable (PNNL-formula, terrain-coevolved)
> soil depth across two test catchments (AR, CA) shows the recovery
> mechanism quantitatively in saturation dynamics, water balance
> partitioning, and storage–discharge hysteresis.

**Then a list of what the project produced** (3–5 bullets):
- a pip-installable Python package with 4 subpackages (`io`, `diagnostics`, `spatial`, `figures`)
- a YAML-driven configuration system declaring 4 DHSVM scenarios
- a parallelizable HPC kernel (3 implementations, equivalence-tested)
- 66 pytest unit + integration tests, all passing
- 2 publication-quality figures generated end-to-end via CLI
- SLURM deployment script for DCC

---

## Section 2 — Engineering structure (~1 page)

This is where the **course grade lives**. Walk through the package
structure (insert this directly):

```
SEED/
├── hydroterrain/
│   ├── config.py            ← Scenario dataclass + YAML loader
│   ├── cli.py               ← argparse: inspect, compare, spatial-map
│   ├── io/
│   │   ├── timeseries.py    ← 3 readers: Aggregated, saturation, Stream.Flow
│   │   └── spatial.py       ← TableDepth.bin reader (float32, T×NY×NX)
│   ├── diagnostics/
│   │   ├── water_balance.py ← monthly P, ET, Q, runoff ratio
│   │   ├── fdc.py           ← empirical flow duration curve
│   │   └── hysteresis.py    ← storage-discharge pairs + storm extraction
│   ├── spatial/
│   │   └── saturation_freq.py ← 3 equivalent kernels: loop, numpy, numba
│   └── figures/
│       ├── comparison.py    ← 4-panel time-series figure
│       ├── spatial_map.py   ← 3-panel saturation-frequency map
│       └── obs_comparison.py ← stub for manuscript phase
├── tests/                   ← 66 tests, 5 modules
├── benchmarks/              ← bench_saturation_freq.py
├── slurm/                   ← spatial_maps.sh (DCC)
├── scenarios.yaml           ← declares 4 scenarios
└── pyproject.toml           ← v0.3.0 + [dev] + [hpc] extras
```

**Design choices to highlight** (one short paragraph each):

- **YAML-driven scenarios over directory naming.** Why: explicit
  is better than convention; reproducibility and onboarding for
  a future collaborator are both improved. Adding a new scenario
  is one YAML block, not a new code path.
- **One reader per file format.** Why: single-responsibility
  principle; each reader has its own test module; date-format
  quirks (DHSVM mixes `MM/DD/YYYY-HH:MM:SS` and `MM.DD.YYYY-HH:MM:SS`)
  are isolated.
- **Three equivalent kernel implementations.** Why: enables both
  honest profiling (loop vs vectorized vs JIT) and graceful
  fallback if Numba is absent. Equivalence is enforced by tests.
- **CLI subcommands rather than scripts.** Why: `inspect`,
  `compare`, `spatial-map` share argument parsing, scenario
  loading, and error handling. New diagnostics add a subcommand,
  not a new script.
- **Stub for `obs_comparison.py`.** Why: documents the API the
  next phase will use (NotImplementedError with full docstring),
  shows architectural foresight.

---

## Section 3 — Tests + reproducibility (~½ page)

**One short paragraph + the test taxonomy table.**

> The toolkit is tested with 66 pytest cases across 5 modules. Tests
> cover four levels: unit (single-function correctness), integration
> (subpackage cooperation), equivalence (the three saturation-frequency
> kernels must produce identical output), and CLI smoke tests.
> Synthetic fixtures are used everywhere — no test depends on real
> DHSVM outputs being present, which is essential for CI portability.

| Test module | Count | Coverage focus |
|---|---|---|
| `test_config.py` | 12 | Scenario dataclass, YAML loading, error paths |
| `test_io_timeseries.py` | 13 | 3 text-format readers, date parsing |
| `test_io_spatial.py` | 8 | Binary map reader, mask logic, grid mismatch |
| `test_diagnostics.py` | 16 | Water balance, FDC, hysteresis, storm events |
| `test_spatial.py` | 17 | Kernel correctness + equivalence across 3 impls |
| **total** | **66** | All passing on `pytest` (3.5 s wall time) |

**Reproducibility statement**:

> A fresh checkout of the repo runs end-to-end with three commands:
>
>     python -m venv .venv && source .venv/bin/activate
>     pip install -e ".[dev,hpc]"
>     python -m pytest && python -m hydroterrain.cli compare ...
>
> All paths are declared in `scenarios.yaml`; no hardcoded paths in
> source code.

---

## Section 4 — HPC and profiling (~1 page)

**Reference `docs/profiling_note.md` for full detail; in the report itself, summarize.**

Three sentences + the table from the profiling note + three observation paragraphs:

- vectorize-then-compile chain delivers ~225× over naive loop
- Numba speedup grows with workload size (1.65× → 2.88×)
- the bottleneck is memory bandwidth, which is why the curve is sub-linear

The benchmark script can be re-run with one command, and the JSON
output is committed alongside the source for grader reproducibility.

---

## Section 5 — Scientific findings (~1 page)

**This is where the figures earn their place. Two figures + interpretation.**

### 5.1 Time-series comparison (Day 2 figures)

Insert `figures/AR_comparison.png` and `figures/CA_comparison.png`.

Key numbers from the CLI output:

| Scenario | P (mm/mo) | ET (mm/mo) | Q (mm/mo) | runoff ratio |
|---|---|---|---|---|
| AR_unif | 151.0 | 79.8 | 69.7 | 0.376 |
| AR_var  | 151.0 | 79.8 | 63.1 | 0.340 |
| CA_unif | 151.0 | 79.8 | 68.2 | 0.351 |
| CA_var  | 151.0 | 79.8 | 62.4 | 0.320 |

**One paragraph of interpretation**:

> Variable-depth treatment shifts ~6 mm/month of water from
> saturation-excess streamflow into subsurface storage, in both
> basins (AR: −6.6 mm/mo, −9.5%; CA: −5.8 mm/mo, −8.5%). This is
> consistent with the storage-capacity argument from the April 4
> report: deeper soil where the terrain coevolution rule predicts
> deeper soil (slope × 0.7 + elevation × 0.3) raises storage
> capacity, attenuating peak flows and feeding low-flow recession
> through subsurface return rather than rapid surface runoff.
> Panel (a) confirms this in the dry tail of the FDC: AR_unif
> falls off more sharply at high exceedance because its uniformly
> thick soil dries everywhere together, while AR_var sustains
> baseflow longer because its valley-bottom thick layers act as
> distributed storage.

### 5.2 Spatial saturation-frequency comparison (Day 3 figures)

Insert `figures/AR_spatial_freq.png` and `figures/CA_spatial_freq.png`.

**One paragraph honest interpretation** (this is important — the
spatial figure does NOT show what we initially expected, and saying
that clearly is more rigorous than overclaiming):

> The 3-panel maps reveal that under both treatments and both
> basins, saturation at the 0.05 m threshold concentrates almost
> exclusively along the modeled stream network (the bright yellow
> linear features). Panel (c) — the difference map — shows only
> sparse, scattered cells where the variable-depth treatment changes
> saturation frequency, and most of those cells lie immediately
> adjacent to the stream channels rather than on the hillslopes.
> This is a useful negative result: it means the depth-treatment
> signal is a *storage-magnitude* effect (visible in the time-series
> diagnostics) rather than a *spatial-pattern* effect at the
> saturation threshold. A more sensitive threshold (e.g. z ≤ 1 m,
> "shallow water table" rather than "saturated") would likely
> reveal hillslope-scale differences and is recommended for the
> manuscript phase.

---

## Section 6 — Limitations & future work (~½ page)

**Be explicit about scope, then point to manuscript-phase plans.**

Course-phase scope decisions (deliberate):
- 4 scenarios (uniform/variable × AR/CA), not the full burn × LAI matrix
- 12 monthly water-table dumps, not hourly (storage-cost trade-off)
- saturation threshold = 0.05 m only

Manuscript-phase extensions, with stub APIs already in place:
- observed-vs-simulated FDC overlay (`obs_comparison.py` stub)
- burn-severity × saturation-frequency zonal stats
- TWI-based independent reference for saturation patterns
- multi-threshold spatial diagnostic (z ≤ 0.05, 0.5, 1.0 m) — would
  address the spatial figure interpretation issue noted in §5.2

---

## Section 7 — Acknowledgments + license (~3 lines)

Built for CEE 690. Code is MIT-licensed. DHSVM is from PNNL.
Underlying scenario data: Wigmosta et al. (1994) framework.
Pre-fire DEM-to-DHSVM toolchain from `DHSVM_Stream_Toolkit_ThatWorks`
(your own upstream repo).

---

# Suggested page budget

| Section | Pages |
|---|---|
| 1. Framing | 0.5 |
| 2. Engineering structure | 1.0 |
| 3. Tests + reproducibility | 0.5 |
| 4. HPC profiling | 1.0 |
| 5. Scientific findings | 1.5 |
| 6. Limitations + future work | 0.5 |
| 7. Acknowledgments | 0.1 |
| **total** | **~5 pages** + figures |

If the grading rubric specifies a different length, scale section 5
(scientific) up or down — it has the most flexibility.
