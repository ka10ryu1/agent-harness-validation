#!/bin/bash
# Build the hidden tests (never shown to the agents) against the local Test 5c build.
#   tasks/test5c/hidden/build.sh [build-dir]       (default build-t5c, relative to $T5_WORK)
# Three binaries go to $T5_WORK/hidden: t5c_hidden (the new seeds, this folder), t5c_hidden5b (Test 5b's PRs 1-4)
# and t5c_box (Test 5's box filter). Headers come from $T5_WORK/t5c-try (the whole queue).
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${T5_WORK:-$(cd "$HERE/../.." && pwd)/.tools/t5}
export PATH=$W/tc/bin:$PATH
B=$W/${1:-build-t5c}
mkdir -p "$W/hidden"
for pair in "t5c_hidden:$HERE/hidden/hidden_test.cpp" "t5c_hidden5b:$HERE/../test5b/hidden/hidden_test.cpp" \
            "t5c_box:$HERE/../test5/hidden/hidden_test.cpp"; do
  x86_64-conda-linux-gnu-g++ -O1 -g -std=c++17 -I"$W/t5c-try/modules/core/include" \
    -I"$W/t5c-try/modules/imgproc/include" -I"$W/t5c-try/modules/video/include" -I"$B" "${pair#*:}" \
    -o "$W/hidden/${pair%%:*}" -L"$B/lib" -lopencv_video -lopencv_imgproc -lopencv_geometry -lopencv_core \
    -Wl,-rpath,"$B/lib" -Wl,-rpath-link,"$B/lib"
done
