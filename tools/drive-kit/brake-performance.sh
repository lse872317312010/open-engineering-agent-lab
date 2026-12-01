#!/usr/bin/env bash
set -eu
kit=$(cd "$(dirname "$0")" && pwd)
out=${1:?usage: bash brake-performance.sh OUTPUT [solver options]}
shift
bash "$kit/drive.sh" startup-bus "$out" --end-ms 32 --source-ohm 1 --no-sink --threshold 0.95 --chopper-ohm 8 --capacitance-uf 80 --ovp-offset-v -0.2 --ovp-phase-us 37.5 --ovp-filter-us 75 --cap-esr-ohm .1 --delay-ticks 2 "$@"
PYTHONPATH="$kit/src" "$kit/.drive-runtime/venv/bin/python" "$kit/benchmarks/p7_braking_performance.py" "$out" "$kit/requests/startup/protocol.json" "$kit/model/cycle-plant.json"
