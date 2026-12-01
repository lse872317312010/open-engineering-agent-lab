#!/usr/bin/env bash
set -eu
export OPENBLAS_NUM_THREADS=1
kit=$(cd "$(dirname "$0")" && pwd)
out=${1:?usage: bash impulse-feedback.sh OUTPUT [solver options]}
shift
bash "$kit/brake-horizon.sh" "$out" --observer-bias "$kit/model/observer-bias.json" "$@"
PYTHONPATH="$kit/src" "$kit/.drive-runtime/venv/bin/python" "$kit/benchmarks/p7_impulse_report.py" "$out"
