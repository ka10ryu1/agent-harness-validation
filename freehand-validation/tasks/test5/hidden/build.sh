#!/bin/bash
# Build the hidden tests (never shown to the agents) against a local OpenCV build.
#   tasks/test5/hidden/build.sh <build-dir> <out-name> [extra compiler flags]
#   e.g. hidden/build.sh build-pr hidden_test;  hidden/build.sh build-asan hidden_test_asan -fsanitize=address
# <build-dir> is relative to the work area $T5_WORK (default freehand-validation/.tools/t5); the binary goes to
# $T5_WORK/hidden/<out-name>. Headers come from $T5_WORK/pr (a worktree of opencv at a03b821bba).
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${T5_WORK:-$(cd "$HERE/../.." && pwd)/.tools/t5}
export PATH=$W/tc/bin:$PATH
B=$W/$1
mkdir -p "$W/hidden"
x86_64-conda-linux-gnu-g++ -O1 -g -std=c++17 "${@:3}" -I"$W/pr/modules/core/include" -I"$W/pr/modules/imgproc/include" -I"$B" \
  "$HERE/hidden/hidden_test.cpp" -o "$W/hidden/$2" -L"$B/lib" -lopencv_imgproc -lopencv_geometry -lopencv_core \
  -Wl,-rpath,"$B/lib" -Wl,-rpath-link,"$B/lib"
