#!/usr/bin/env bash
# Build only the local observer. Provide xFEMM source with built static libraries.
set -euo pipefail
xf=$(realpath "${1:?provide the pinned xFEMM source root}")
c="$xf/cfemm"
b="$xf/build"
test "$(git -C "$xf" rev-parse HEAD)" = 1dba5a3133ad1619d6c767edd7f6aa52a6d7a085
git -C "$xf" diff --quiet HEAD -- cfemm
out=${2:?provide a new executable path}
test ! -e "$out" && test ! -L "$out" || exit 2
g++ -O3 -DNDEBUG -std=gnu++17 -I"$c/fpproc" -I"$b/libfemm" -I"$c/libfemm" \
    -I"$c/libfemm/liblua" -I"$c/fsolver" -I"$c/fmesher" "$(dirname "$0")/mask_probe.cpp" \
    -Wl,--start-group "$b"/{fpproc/libfpproc.a,fsolver/libfsolver.a,fmesher/libfmesher.a} \
    "$b"/{fmesher/libtriangle.a,fmesher/libtangle.a,libfemm/libfemm.a,libfemm/libluacomplex.a} \
    -Wl,--end-group -o "$out"
