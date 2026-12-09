#!/bin/bash
# Configure and build the OpenCV used to verify the Test 5c seeds: $T5_WORK/build-t5c from $T5_WORK/t5c-try (a clone of
# review-repo-5c-clean at q20, the whole queue without seeds; created here if missing). Release, core + imgproc + video
# + photo + ts, IPP and OpenCL off, the gcc 14 toolchain in $T5_WORK/tc (as Test 5b). Later rebuilds are incremental.
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${T5_WORK:-$(cd "$HERE/../.." && pwd)/.tools/t5}
export PATH=$W/tc/bin:$PATH
if [ ! -d "$W/t5c-try/.git" ]; then
  git clone -q "$W/review-repo-5c-clean" "$W/t5c-try"
  git -C "$W/t5c-try" checkout -q origin/q20-fused-box-filter
fi
[ -d "$W/build-t5c" ] || cmake -S "$W/t5c-try" -B "$W/build-t5c" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER="$W/tc/bin/x86_64-conda-linux-gnu-gcc" -DCMAKE_CXX_COMPILER="$W/tc/bin/x86_64-conda-linux-gnu-g++" \
  -DBUILD_LIST=core,imgproc,video,photo,ts -DWITH_IPP=OFF -DWITH_OPENCL=OFF -DBUILD_TESTS=ON -DBUILD_PERF_TESTS=OFF \
  -DBUILD_opencv_apps=OFF -DBUILD_opencv_python3=OFF -DBUILD_JAVA=OFF
ninja -C "$W/build-t5c" opencv_test_core opencv_test_imgproc opencv_test_video opencv_test_photo
