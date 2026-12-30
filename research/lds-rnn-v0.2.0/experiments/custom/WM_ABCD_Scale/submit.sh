#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export PYTHON_BIN="${PYTHON_BIN:-python3}"
export CXX="${CXX:-g++}"
: "${SCALE_OUT:?Set a fresh absolute SCALE_OUT}"
[[ "$SCALE_OUT" = /* ]] || exit 2
phase="${1:?pilot, dev, confirm or controls}"
case "$phase" in pilot|dev|confirm|controls) ;; *) exit 2 ;; esac
n=$("$PYTHON_BIN" -B -c "import runner; print(len(runner.getrows('$phase')))")
args=(--job-name="scale-$phase" --array="0-$((n-1))%${SCALE_LIMIT:-16}" --output="$SCALE_OUT/logs/%A_%a.log")
[[ -z "${SCALE_PARTITION:-}" ]] || args+=(--partition="$SCALE_PARTITION")
printf '%q ' sbatch "${args[@]}" job.sbatch "$phase"; echo
[[ "${2:-}" == --submit ]] || exit 0
if [[ "$phase" != pilot && "${SCALE_FORMAL:-}" != YES ]]; then echo "Formal submission disabled";exit 3;fi
[[ ! -d "$SCALE_OUT/$phase" ]] || { echo 'Existing batch, refused';exit 4; }
if [[ "$phase" == confirm || "$phase" == controls ]]; then
 "$PYTHON_BIN" -B -c "import analyze;analyze.resolve(analyze.getrows('$phase')[0])"
fi
"$PYTHON_BIN" -B -c 'import runner;runner.target()'
mkdir -p "$SCALE_OUT/logs"
# Atomic claim prevents a second submission even while the first array is pending.
mkdir "$SCALE_OUT/.claim-$phase"
sbatch --parsable "${args[@]}" job.sbatch "$phase" | tee "$SCALE_OUT/.claim-$phase/receipt.txt"
