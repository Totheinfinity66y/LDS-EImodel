#!/usr/bin/env bash
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
batch=$1
offset=$2
idx=$(( SLURM_ARRAY_TASK_ID + offset ))
echo "Job=$SLURM_JOB_ID batch=$batch index=$idx node=$(hostname)"
exec "$LDS_PYTHON" -B -u train.py "$batch" "$idx"
