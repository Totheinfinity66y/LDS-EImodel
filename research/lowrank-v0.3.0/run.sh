#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [[ -f site.env ]]; then source ./site.env; fi
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 BLIS_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1
export LDS_OUT="${LDS_OUT:-$PWD/runs}"
[[ "$LDS_OUT" = /* ]] || export LDS_OUT="$PWD/$LDS_OUT"
if [[ -z "${LDS_PYTHON:-}" && -x .venv/bin/python ]]; then LDS_PYTHON="$PWD/.venv/bin/python"; fi
export LDS_PYTHON="$(command -v "${LDS_PYTHON:-python3}")"
[[ -x "$LDS_PYTHON" ]] || { echo "Set LDS_PYTHON to a working Python interpreter" >&2;exit 2; }
action="${1:-help}"
if [[ $# -gt 0 ]]; then shift; fi
case "$action" in
 prepare)
   if [[ -x .venv/bin/python ]]; then echo '.venv already exists. Use bash run.sh check or choose a new directory.'; exit 2; fi
   if [[ -f WHEELS.sha256 && -d wheelhouse ]];then sha256sum -c WHEELS.sha256; fi
   [[ -d wheelhouse ]] || { echo "No wheels found. See README for pip or environment instructions.";exit 2; }
   "$LDS_PYTHON" -c "import platform,sys; assert (sys.version_info[:2] == (3,12) and platform.machine()=='x86_64' and sys.platform=='linux'), 'Bundled offline install requires Linux x86_64 CPython 3.12'"
   "$LDS_PYTHON" -m venv .venv
   .venv/bin/python -m pip install --disable-pip-version-check --no-index --find-links=wheelhouse -r requirements.txt
   .venv/bin/python -B verify.py --numeric ;;
 check) "$LDS_PYTHON" -B verify.py --numeric ;;
 dry|submit|retry|dry-retry)
   "$LDS_PYTHON" -B verify.py
   if [[ "$action" == submit || "$action" == retry ]]; then command -v sbatch >/dev/null || { echo 'sbatch is not in PATH'; exit 2; }; fi
   "$LDS_PYTHON" -B schedule.py "$action" "$@" ;;
 summary) "$LDS_PYTHON" -B summarize.py "$@" ;;
 *) echo 'bash run.sh prepare | check | {dry,submit,dry-retry,retry,summary} {dev80,rank720,all}'; exit 2 ;;
esac
