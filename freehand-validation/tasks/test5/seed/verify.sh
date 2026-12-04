#!/bin/bash
# Verify the seeded items on a local OpenCV build (not needed to run Test 5; see tasks/test5/README.md).
#   tasks/test5/seed/verify.sh <build-dir> <src-tree> <config>...    config: Q, a bug ID (A1 ...), or ALL
# <build-dir> and <src-tree> are relative to the work area $T5_WORK (default freehand-validation/.tools/t5);
# the source tree must be a worktree of $T5_WORK/opencv at a03b821bba. For each config: reset the tree, inject,
# rebuild, run the filter gtests and the hidden tests (hidden/build.sh). Results: $T5_WORK/results/<config>.txt
#   HIDDEN=hidden_test_asan TAG=asan- ...   use the ASan build of the hidden tests and prefix the result files
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${T5_WORK:-$(cd "$HERE/../.." && pwd)/.tools/t5}
export PATH=$W/tc/bin:$PATH
B=$W/$1; SRC=$W/$2; shift 2
R=$W/results; mkdir -p "$R"
FILTER='*Blur*:*BoxFilter*:*boxFilter*:*Filter2D*:*SepFilter*:*Filter*:*Morph*:*Erode*:*Dilate*:*Gauss*:*Sobel*:*Scharr*:*Laplac*'
for cfg in "$@"; do
  out=$R/${TAG:-}$cfg.txt
  (cd "$SRC" && git checkout -q -- modules && python3 "$HERE/seed/inject.py" . $cfg) > "$out"
  if ! (cd "$B" && ninja -j3 opencv_test_imgproc > "$R/${TAG:-}$cfg.build.log" 2>&1); then
    echo "BUILD FAILED" >> "$out"; continue
  fi
  grep -E "(filter\.simd|box_filter).*warning:" "$R/${TAG:-}$cfg.build.log" | sort -u | sed 's/^/WARN /' >> "$out"
  OPENCV_TEST_DATA_PATH=$W/extra/testdata timeout 900 "$B/bin/opencv_test_imgproc" --gtest_filter="$FILTER" > "$R/${TAG:-}$cfg.gtest.log" 2>&1
  echo "gtest exit=$?" >> "$out"
  grep -E "^\[  (PASSED|FAILED)  \]" "$R/${TAG:-}$cfg.gtest.log" | sort -u >> "$out"
  timeout 900 "$W/hidden/${HIDDEN:-hidden_test}" > "$R/${TAG:-}$cfg.hidden.log" 2>&1
  echo "hidden exit=$?" >> "$out"
  grep -E "^(PASS|FAIL) " "$R/${TAG:-}$cfg.hidden.log" >> "$out"
done
cd "$SRC" && git checkout -q -- modules
