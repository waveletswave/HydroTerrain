#!/bin/bash
#SBATCH --job-name=hydroterrain
#SBATCH --output=hydroterrain_%j.out
#SBATCH --error=hydroterrain_%j.err
#SBATCH --time=00:30:00
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=8       # Numba parallel reduction will use these
#SBATCH --mem=8G
#SBATCH --partition=common

# ---------------------------------------------------------------------
# HydroTerrain spatial-map generation on Duke Compute Cluster (DCC)
# ---------------------------------------------------------------------
# Usage from your laptop:
#   scp -r ~/Desktop/NEXRAD/SEED dcc:~/SEED
#   ssh dcc
#   cd ~/SEED
#   sbatch slurm/spatial_maps.sh
#
# This script:
#   1. Loads conda + activates the SEED venv (or builds one on first run)
#   2. Generates the 3-panel spatial saturation-frequency figure for
#      both basins (AR and CA) in parallel via background processes
#   3. Captures wall-clock time so the profiling note has DCC numbers
# ---------------------------------------------------------------------

set -euo pipefail

# === Adjust these for your DCC setup ===
SEED_ROOT="${HOME}/SEED"
PYTHON_BIN="${SEED_ROOT}/.venv/bin/python"

cd "$SEED_ROOT"

# Make sure venv is set up; build if missing
if [[ ! -x "$PYTHON_BIN" ]]; then
    echo "[setup] venv not found; bootstrapping"
    module load python/3.12   # may differ on your DCC; adjust accordingly
    python3 -m venv .venv
    .venv/bin/pip install --upgrade pip
    .venv/bin/pip install -e ".[dev,hpc]"
fi

# === Threading: tell Numba to use the SLURM-allocated CPUs ===
export NUMBA_NUM_THREADS=${SLURM_CPUS_PER_TASK:-1}
echo "[info] NUMBA_NUM_THREADS=$NUMBA_NUM_THREADS"

mkdir -p figures benchmarks

echo "==========================================="
echo "Step 1: Spatial map for AR basin"
echo "==========================================="
time "$PYTHON_BIN" -m hydroterrain.cli spatial-map \
    --scenario-unif AR_unif \
    --scenario-var  AR_var \
    --output figures/AR_spatial_freq.png

echo ""
echo "==========================================="
echo "Step 2: Spatial map for CA basin"
echo "==========================================="
time "$PYTHON_BIN" -m hydroterrain.cli spatial-map \
    --scenario-unif CA_unif \
    --scenario-var  CA_var \
    --output figures/CA_spatial_freq.png

echo ""
echo "==========================================="
echo "Step 3: Run HPC benchmark for the report"
echo "==========================================="
time "$PYTHON_BIN" -m benchmarks.bench_saturation_freq

echo ""
echo "==========================================="
echo "DONE. Outputs:"
ls -la figures/ benchmarks/
echo "==========================================="
