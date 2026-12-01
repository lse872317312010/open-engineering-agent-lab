#!/usr/bin/env bash
set -euo pipefail
kit=$(cd "$(dirname "$0")" && pwd)
runtime="$kit/.drive-runtime"
mkdir -p "$runtime"
if [[ $# == 0 || ${1:-} == '--help' ]]; then
    echo 'bash drive.sh replay pass|fail --output DIR'
    if [[ -f "$kit/model/local-field-table.json" ]]; then
        echo 'bash drive.sh fast requests/long.json --output DIR'
    fi
    if [[ -f "$kit/model/cycle-envelope.json" ]]; then
        echo 'bash drive.sh cycle requests/long.json --output DIR'
        if [[ -f "$kit/model/cycle-plant.json" ]]; then
            echo 'bash drive.sh cycle-wide requests/turn.json --output DIR'
        fi
        echo 'bash drive.sh cycle-native requests/quarter.json --output DIR'
    fi
    if [[ -f "$kit/requests/startup/protocol.json" ]]; then
        echo 'bash drive.sh startup-bus OUTPUT_DIR [--source-ohm R] [--threshold A] [--no-sink] [--fixed-reading]'
    fi
    echo 'bash drive.sh field field-request.json --output DIR'
    echo 'bash drive.sh run request.json --output DIR'
    echo 'Prerequisites: Linux, Python 3.12 with venv, git, flock, make and GCC/G++.'
    exit 0
fi
exec 9>"$runtime/setup.lock"
flock 9
dep_hash=$(sha256sum "$kit/requirements-drive.txt" | cut -d' ' -f1)
if [[ ! -x "$runtime/venv/bin/python" || ! -f "$runtime/python-$dep_hash" ]]; then
    python3.12 -m venv "$runtime/venv"
    "$runtime/venv/bin/python" -m pip install -r "$kit/requirements-drive.txt"
    touch "$runtime/python-$dep_hash"
fi
python_bin="$runtime/venv/bin/python"
if [[ $1 == run || $1 == field || $1 == fast || $1 == cycle || $1 == cycle-native || $1 == cycle-wide || $1 == startup-bus ]]; then
    if [[ -n ${XFEMM_BIN:-} ]]; then
        solver=$(realpath "$XFEMM_BIN")
    else
        revision=1dba5a3133ad1619d6c767edd7f6aa52a6d7a085
        source_dir="$runtime/xfemm"
        if [[ ! -d "$source_dir/.git" ]]; then
            git init -q "$source_dir"
        fi
        if ! git -C "$source_dir" cat-file -e "$revision^{commit}" 2>/dev/null; then
            git -C "$source_dir" fetch --depth 1 https://github.com/crobarcro/xfemm.git "$revision"
        fi
        git -C "$source_dir" checkout -q --detach "$revision"
        solver="$source_dir/cfemm/bin/femmcli"
        if [[ ! -f "$runtime/solver-ready" || ! -x "$solver" ]]; then
            export PATH="$runtime/venv/bin:$PATH"
            cmake -S "$source_dir/cfemm" -B "$runtime/build" -DCMAKE_BUILD_TYPE=Release
            cmake --build "$runtime/build" --target femmcli-bin --parallel 2
            touch "$runtime/solver-ready"
        fi
    fi
    if [[ $1 != startup-bus ]]; then
        set -- "$@" --xfemm "$solver"
    fi
fi
flock -u 9
exec 9>&-
export OPENBLAS_NUM_THREADS=1
export PYTHONPATH="$kit/src"
if [[ $1 == startup-bus ]]; then
    shift
    exec "$python_bin" "$kit/benchmarks/p7_startup_bus.py" "$kit/requests/startup/protocol.json" "$kit/model" "$solver" "$@"
fi
if [[ $1 == cycle-wide ]]; then
    shift
    exec "$python_bin" "$kit/benchmarks/p7_local_drive.py" --kit "$kit" --cycle --wide "$@"
fi
if [[ $1 == cycle-native ]]; then
    shift
    exec "$python_bin" "$kit/benchmarks/p7_local_drive.py" --kit "$kit" --cycle --native "$@"
fi
if [[ $1 == cycle ]]; then
    shift
    exec "$python_bin" "$kit/benchmarks/p7_local_drive.py" --kit "$kit" --cycle "$@"
fi
if [[ $1 == fast ]]; then
    shift
    exec "$python_bin" "$kit/benchmarks/p7_local_drive.py" --kit "$kit" "$@"
fi
if [[ $1 == field ]]; then
    shift
    exec "$python_bin" "$kit/benchmarks/p7_drive_field_point.py" --bundle "$kit/model" "$@"
fi
exec "$python_bin" "$kit/benchmarks/p7_drive_experiment.py" --kit "$kit" "$@"
