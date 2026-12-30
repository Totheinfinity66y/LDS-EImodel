#!/usr/bin/env bash
#SBATCH --cpus-per-task=1
#SBATCH --time=12:00:00
#SBATCH --mem=4G
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export TMPDIR="${SLURM_TMPDIR:-$SCALE_OUT/tmp}"
mkdir -p "$TMPDIR"
exec "$PYTHON_BIN" -B runner.py run "$1" "$SLURM_ARRAY_TASK_ID"
