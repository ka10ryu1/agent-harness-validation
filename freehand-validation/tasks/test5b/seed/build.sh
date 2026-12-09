#!/bin/bash
# Configure and build the OpenCV used to verify the Test 5b seeds: $T5_WORK/build-t5b from $T5_WORK/t5b-try
# (run make_repo.sh --verify-tree first). Release, core + imgproc + ts, IPP and OpenCL off, the gcc 14 toolchain in
# $T5_WORK/tc (the same as Test 5's build-pr). Later rebuilds are incremental (seed/verify.sh runs ninja itself).
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)
W=${T5_WORK:-$(cd "$HERE/../.." && pwd)/.tools/t5}
export PATH=$W/tc/bin:$PATH
[ -d "$W/build-t5b" ] || cmake -S "$W/t5b-try" -B "$W/build-t5b" -G Ninja -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_C_COMPILER="$W/tc/bin/x86_64-conda-linux-gnu-gcc" -DCMAKE_CXX_COMPILER="$W/tc/bin/x86_64-conda-linux-gnu-g++" \
  -DBUILD_LIST=core,imgproc,ts -DWITH_IPP=OFF -DWITH_OPENCL=OFF -DBUILD_TESTS=ON -DBUILD_PERF_TESTS=OFF \
  -DBUILD_opencv_apps=OFF -DBUILD_opencv_python3=OFF -DBUILD_JAVA=OFF
ninja -C "$W/build-t5b" opencv_test_imgproc opencv_test_core
