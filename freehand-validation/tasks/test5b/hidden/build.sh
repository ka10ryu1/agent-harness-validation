#!/bin/bash
# Build the hidden tests (never shown to the agents) against a local OpenCV build.
#   tasks/test5b/hidden/build.sh <build-dir> [suffix] [extra compiler flags]
# <build-dir> is relative to the work area $T5_WORK (default freehand-validation/.tools/t5). Two binaries go to
# $T5_WORK/hidden: t5b_hidden<suffix> (PRs 1-4, this folder) and t5b_box<suffix> (PR 5, tasks/test5/hidden).
# Headers come from $T5_WORK/t5b-try (the Test 5b base; the public headers are the same in every PR).
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${T5_WORK:-$(cd "$HERE/../.." && pwd)/.tools/t5}
export PATH=$W/tc/bin:$PATH
B=$W/$1; SUF=${2:-}
mkdir -p "$W/hidden"
for pair in "t5b_hidden:$HERE/hidden/hidden_test.cpp" "t5b_box:$HERE/../test5/hidden/hidden_test.cpp"; do
  x86_64-conda-linux-gnu-g++ -O1 -g -std=c++17 "${@:3}" -I"$W/t5b-try/modules/core/include" \
    -I"$W/t5b-try/modules/imgproc/include" -I"$B" "${pair#*:}" -o "$W/hidden/${pair%%:*}$SUF" \
    -L"$B/lib" -lopencv_imgproc -lopencv_geometry -lopencv_core -Wl,-rpath,"$B/lib" -Wl,-rpath-link,"$B/lib"
done
