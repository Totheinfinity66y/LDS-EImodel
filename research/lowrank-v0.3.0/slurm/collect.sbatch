#!/usr/bin/env bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
args=("$1")
if [[ "${2:-all}" == all ]]; then args+=(--require-complete); fi
exec "$LDS_PYTHON" -B -u summarize.py "${args[@]}"
