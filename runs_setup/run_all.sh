#!/bin/bash
# Run all 4 DHSVM scenarios for the HydroTerrain course project.
# Layout:
#   ~/Desktop/NEXRAD/SEED/runs_setup/      <-- this script + 4 .dhs files
#   ~/Desktop/NEXRAD/SEED/runs/            <-- DHSVM outputs land here
#
# Output prefix is "<runs_parent>/<scenario>/S" = 51 chars,
# leaving 77 chars for filename suffixes (DHSVM NAMESIZE = 128).

set -e

DHSVM_BIN="/Users/benthosyy/Desktop/CodeBits/DHSVM-PNNL-2025/DHSVM/sourcecode/DHSVM3.2"
DHS_DIR="$(cd "$(dirname "$0")" && pwd)"
SEED_ROOT="/Users/benthosyy/Desktop/NEXRAD/SEED"
RUNS_PARENT="$SEED_ROOT/runs"

# === Sanity ===
if [ ! -x "$DHSVM_BIN" ]; then
    echo "ERROR: DHSVM binary not found / not executable: $DHSVM_BIN"
    exit 1
fi
for s in AR_unif AR_var CA_unif CA_var; do
    if [ ! -f "$DHS_DIR/$s.dhs" ]; then
        echo "ERROR: missing $DHS_DIR/$s.dhs"
        exit 1
    fi
done

# === Make sure output subdirs exist ===
echo "=> Creating output dirs under: $RUNS_PARENT"
mkdir -p "$RUNS_PARENT"
for s in AR_unif AR_var CA_unif CA_var; do
    mkdir -p "$RUNS_PARENT/$s"
done

# === Run all 4 ===
START_TIME=$(date +%s)
for s in AR_unif AR_var CA_unif CA_var; do
    echo ""
    echo "=================================================================="
    echo "Running scenario: $s   ($(date '+%H:%M:%S'))"
    echo "Config: $DHS_DIR/$s.dhs"
    echo "=================================================================="
    time "$DHSVM_BIN" "$DHS_DIR/$s.dhs"
done
END_TIME=$(date +%s)

echo ""
echo "=================================================================="
echo "All 4 scenarios complete. Total wall time: $((END_TIME - START_TIME))s."
echo ""
echo "Per-scenario file listing:"
for s in AR_unif AR_var CA_unif CA_var; do
    echo "--- $s ---"
    ls -la "$RUNS_PARENT/$s/" 2>/dev/null | tail -n +4 || echo "  (empty or missing)"
done
echo "=================================================================="
