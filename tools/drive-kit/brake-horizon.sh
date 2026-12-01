#!/usr/bin/env bash
set -eu
export OPENBLAS_NUM_THREADS=1
kit=$(cd "$(dirname "$0")" && pwd)
out=${1:?usage: bash brake-horizon.sh OUTPUT [solver options]}
shift
bash "$kit/brake-performance.sh" "$out" --end-ms 96 --ripple-amplitude-a 0 --brake-ramp-ms 19 "$@"
PYTHONPATH="$kit/src" "$kit/.drive-runtime/venv/bin/python" "$kit/benchmarks/p7_brake_horizon.py" "$out" "$kit/model/cycle-plant.json"
