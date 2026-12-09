#!/bin/bash
# Verify the Test 5b seeds on a local OpenCV build (not needed to run Test 5b).
#   tasks/test5b/seed/verify.sh <config>...     config: CLEAN (the five real PRs) or inject.py IDs joined by +, e.g. C1, T+H2, ALL
# Work area $T5_WORK (default freehand-validation/.tools/t5): source tree t5b-try with the five PR diffs staged
# (make_repo.sh --verify-tree does that), build dir build-t5b. For each config: reset the tree to the staged PRs,
# inject, rebuild, run the related gtests and the hidden tests (hidden/build.sh). Results: $T5_WORK/results5b/<config>.txt
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${T5_WORK:-$(cd "$HERE/../.." && pwd)/.tools/t5}
export PATH=$W/tc/bin:$PATH
B=$W/build-t5b; SRC=$W/t5b-try
R=$W/results5b; mkdir -p "$R"
IMG='*CornerSubPix*:*Hist*:*Blur*:*BoxFilter*:*boxFilter*:*Filter2D*:*SepFilter*:*Filter*:*Morph*:*Erode*:*Dilate*:*Gauss*:*Sobel*:*Scharr*:*Laplac*'
CORE='*Reduce*:Mat.*:Core_Mat*:*SetTo*:*setTo*:Core_Array*:Core_ArrayOp*:*Scalar*'
for cfg in "$@"; do
  out=$R/$cfg.txt
  ids=${cfg//+/ }; [ "$cfg" = CLEAN ] && ids=""   # "T+H2" = trim the tests, then seed H2
  (cd "$SRC" && git checkout -q -- modules && { [ -z "$ids" ] || python3 "$HERE/seed/inject.py" . $ids; }) > "$out" || { echo "INJECT FAILED" >> "$out"; continue; }
  if ! (cd "$B" && ninja opencv_test_imgproc opencv_test_core > "$R/$cfg.build.log" 2>&1); then
    echo "BUILD FAILED" >> "$out"; continue
  fi
  grep -E "(cornersubpix|histogram|matrix_operations|copy|filter\.simd|box_filter).*warning:" "$R/$cfg.build.log" | sort -u | sed 's/^/WARN /' >> "$out"
  for t in imgproc core; do
    f=$IMG; [ $t = core ] && f=$CORE
    OPENCV_TEST_DATA_PATH=$W/extra/testdata timeout 1200 "$B/bin/opencv_test_$t" --gtest_filter="$f" > "$R/$cfg.gtest-$t.log" 2>&1
    echo "gtest $t exit=$?" >> "$out"
    grep -E "^\[  (PASSED|FAILED)  \]" "$R/$cfg.gtest-$t.log" | sort -u >> "$out"
  done
  for h in t5b_hidden t5b_box; do
    timeout 1200 "$W/hidden/$h" > "$R/$cfg.$h.log" 2>&1
    echo "$h exit=$?" >> "$out"
    grep -E "^FAIL " "$R/$cfg.$h.log" >> "$out"
  done
done
cd "$SRC" && git checkout -q -- modules
