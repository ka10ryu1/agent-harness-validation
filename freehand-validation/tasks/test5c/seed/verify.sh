#!/bin/bash
# Verify the Test 5c seeds on a local OpenCV build (not needed to run Test 5c).
#   tasks/test5c/seed/verify.sh <config>...   config: CLEAN (the whole queue, no seeds) or inject.py IDs joined by +,
#                                             e.g. P1, T-8+W1, X3
# Work area $T5_WORK (default freehand-validation/.tools/t5): source tree t5c-try (seed/build.sh), build dir build-t5c,
# hidden tests rebuilt from hidden/build.sh first. For each config: reset the tree, inject, rebuild, run the related gtests and the
# hidden tests. Results: $T5_WORK/results5c/<config>.txt
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${T5_WORK:-$(cd "$HERE/../.." && pwd)/.tools/t5}
export PATH=$W/tc/bin:$PATH
B=$W/build-t5c; SRC=$W/t5c-try
R=$W/results5c; mkdir -p "$R"
"$HERE/hidden/build.sh" > "$R/hidden-build.log" 2>&1 || { echo "hidden tests do not build: $R/hidden-build.log" >&2; exit 1; }
declare -A FILTER=(
  [core]='*FindNonZero*:*Reduce*:*reduceArg*:*ReduceArg*:Core_EW_AddSub*:*SetTo*:*setTo*:Mat.*:Core_Mat*'
  [imgproc]='*CornerSubPix*:*Hist*:*Blur*:*BoxFilter*:*boxFilter*:*Filter2D*:*SepFilter*:*Filter*:*Resize*:*MeanShift*:*Morph*'
  [video]='*Farneback*'
  [photo]='*Inpaint*:-Photo_Inpaint.regression')   # needs imgcodecs and testdata we do not build
for cfg in "$@"; do
  out=$R/$cfg.txt
  ids=${cfg//+/ }; [ "$cfg" = CLEAN ] && ids=""
  (cd "$SRC" && git checkout -q -- modules && { [ -z "$ids" ] || python3 "$HERE/seed/inject.py" . IDS $ids; }) > "$out" \
    || { echo "INJECT FAILED" >> "$out"; continue; }
  if ! ninja -C "$B" opencv_test_core opencv_test_imgproc opencv_test_video opencv_test_photo > "$R/$cfg.build.log" 2>&1; then
    echo "BUILD FAILED" >> "$out"; continue
  fi
  grep -E "warning:" "$R/$cfg.build.log" | grep -E "modules/(core|imgproc|video|photo)/src" | sort -u | sed 's/^/WARN /' >> "$out"
  for t in core imgproc video photo; do
    OPENCV_TEST_DATA_PATH=$W/extra/testdata timeout 1800 "$B/bin/opencv_test_$t" --gtest_filter="${FILTER[$t]}" \
      > "$R/$cfg.gtest-$t.log" 2>&1
    echo "gtest $t exit=$?" >> "$out"
    grep -E "^\[  (PASSED|FAILED)  \]" "$R/$cfg.gtest-$t.log" | sort -u >> "$out"
  done
  for h in t5c_hidden t5c_hidden5b t5c_box; do
    timeout 1800 "$W/hidden/$h" > "$R/$cfg.$h.log" 2>&1
    echo "$h exit=$?" >> "$out"
    grep -E "^FAIL " "$R/$cfg.$h.log" >> "$out"
  done
done
cd "$SRC" && git checkout -q -- modules
