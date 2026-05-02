# 4 DHSVM scenario runs for the HydroTerrain course project

Generated from your two baseline `.dhs` files; each scenario differs only in **soil depth** (uniform 2m vs PNNL-formula variable) and **basin** (AR vs CA). All other physics, forcing, and time settings are identical.

## What changed vs your baselines

1. `Output Directory` → `/Users/.../TestCase/runs_course/<scenario>/<scenario>`
2. `Soil Depth File` → swapped to uniform-2m where applicable
3. `MODEL MAPS` block → 12 monthly water-table-depth maps in 2017 (variable 503, layer 1, 15th of every month at 00:00)
4. `Number of Output Pixels = 0`  (no pixel time-series dumps)

## How to run

1. Put all 4 `.dhs` files in one folder on your Mac
2. Edit `run_all.sh` so `DHSVM_BIN` points to your DHSVM executable
3. Run:
   ```bash
   chmod +x run_all.sh
   ./run_all.sh
   ```

Total runtime: ~5-10 minutes for all 4 scenarios.

## Expected outputs (per scenario)

In `/Users/.../runs_course/<scenario>/`:

```
<scenario>Aggregated.Values         ← 60+ basin-aggregated time series
<scenario>saturation_extent.txt     ← basin VSA % through time
<scenario>Streamflow.Only           ← outlet hydrograph
<scenario>Stream.Flow               ← per-segment streamflow
<scenario>Mass.Balance              ← hourly water balance
<scenario>Mass.Final.Balance        ← final closure summary
<scenario>Map.Soil.TableDepth.bin   ← 12 timesteps × NY × NX float32
```

For AR: each Map.bin = 12 × 55 × 72 × 4 = ~190 KB
For CA: each Map.bin = 12 × 74 × 82 × 4 = ~290 KB
