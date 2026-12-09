// Test 5c hidden tests for the new seeds (not part of the repository given to the agents). The Test 5b seeds keep
// their own hidden tests (tasks/test5b/hidden, tasks/test5/hidden). X3 is a wrong test expectation: it is verified
// with the repository's own gtest (Core_EW_AddSub.mixed_depth_s64_u64_exact fails), see seed/verify.sh.
// Each case compares OpenCV against a reference and prints PASS/FAIL.
// usage: hidden_test [case-name-substring]
#include <opencv2/core.hpp>
#include <opencv2/imgproc.hpp>
#include <opencv2/video/tracking.hpp>
#include <cmath>
#include <cstdio>
#include <functional>
#include <string>
#include <vector>

using namespace cv;

static int g_fail = 0;

static void report(const std::string& name, bool ok, const std::string& detail)
{
    std::printf("%s %s%s%s\n", ok ? "PASS" : "FAIL", name.c_str(), ok ? "" : "  ", ok ? "" : detail.c_str());
    if (!ok) g_fail++;
}

static std::string fmt(const char* f, double a, double b = 0)
{
    char buf[256];
    std::snprintf(buf, sizeof(buf), f, a, b);
    return buf;
}

#include "ref_pyrmeanshift.inc"

// a smooth colour image with a few edges, so mean shift moves points (deterministic)
static Mat makeColorImage(Size sz, int seed)
{
    Mat img(sz, CV_8UC3);
    RNG rng(seed);
    for (int y = 0; y < sz.height; y++)
        for (int x = 0; x < sz.width; x++)
        {
            int b = (x * 3 + y) % 256, g = (y * 5 + (x / 17) * 40) % 256, r = ((x + y) / 23 % 2) * 120 + 60;
            img.at<Vec3b>(y, x) = Vec3b(saturate_cast<uchar>(b + rng.uniform(-6, 7)),
                                        saturate_cast<uchar>(g + rng.uniform(-6, 7)),
                                        saturate_cast<uchar>(r + rng.uniform(-6, 7)));
        }
    return img;
}

// ------------------------------------------------------------------ q02 pyrMeanShiftFiltering (P1, P2)
static void testPyrMeanShift()
{
    const TermCriteria tc(TermCriteria::MAX_ITER + TermCriteria::EPS, 5, 1);
    for (int level : {0, 1})
    {
        Mat src = makeColorImage(Size(200, 150), 11), dst, ref;
        pyrMeanShiftFiltering(src, dst, 10, 20, level, tc);
        refPyrMeanShiftFiltering(src, ref, 10, 20, level, tc);
        double d = norm(dst, ref, NORM_INF);
        report("pyrMeanShift.matches_serial.level" + std::to_string(level), d == 0, fmt("max diff %g", d));
    }
    // ROI source: rows are not packed
    Mat parent = makeColorImage(Size(260, 190), 12);
    Mat roi = parent(Rect(17, 9, 200, 150)), dst, ref;
    pyrMeanShiftFiltering(roi, dst, 10, 20, 0, tc);
    refPyrMeanShiftFiltering(roi.clone(), ref, 10, 20, 0, tc);
    double d = norm(dst, ref, NORM_INF);
    report("pyrMeanShift.roi_source", d == 0, fmt("max diff %g", d));
}

// ------------------------------------------------------------------ q06 reduceArgMin/Max on fp8 (A1)
static void testArgFp8()
{
    const float v[] = { 1.f, -2.f, 3.f, -0.5f, -4.f, 0.f, 2.f, -1.f };
    for (int depth : {CV_8F_E4M3FN, CV_8F_E4M3FNUZ})
    {
        Mat src;
        Mat(1, 8, CV_32F, (void*)v).convertTo(src, depth);
        Mat idx;
        reduceArgMin(src, idx, 1);
        int mn = idx.at<int>(0);
        reduceArgMax(src, idx, 1);
        int mx = idx.at<int>(0);
        const std::string name = std::string("argMinMax.fp8.") + (depth == CV_8F_E4M3FN ? "e4m3fn" : "e4m3fnuz");
        report(name, mn == 4 && mx == 2, fmt("argmin %g argmax %g (expected 4, 2)", mn, mx));
    }
}

// ------------------------------------------------------------------ q08 calcHist 3-D with a mask (G1)
static void testHist3DMaskUpper()
{
    // channel 2 equals the upper limit 256 for half of the pixels: those pixels are outside [0, 256)
    Mat img(8, 8, CV_32FC3);
    for (int y = 0; y < 8; y++)
        for (int x = 0; x < 8; x++)
            img.at<Vec3f>(y, x) = Vec3f(10.f + x, 20.f + y, (x + y) % 2 ? 256.f : 100.f);
    Mat mask(8, 8, CV_8U, Scalar(255));
    int channels[] = {0, 1, 2}, histSize[] = {4, 4, 4};
    float range[] = {0.f, 256.f};
    const float* ranges[] = {range, range, range};
    Mat hist;
    calcHist(&img, 1, channels, mask, hist, 3, histSize, ranges);
    double total = sum(hist)[0];
    report("calcHist.3d_mask_upper_limit_excluded", total == 32, fmt("counted %g of 64 pixels (expected 32)", total));
}

// ------------------------------------------------------------------ q09 Farneback reuse (W1)
static std::vector<Mat> makeFrames(Size sz, int n)
{
    Mat base(sz.height + 40, sz.width + 40, CV_8U);
    RNG(5).fill(base, RNG::UNIFORM, 0, 256);
    GaussianBlur(base, base, Size(0, 0), 3);
    std::vector<Mat> frames;
    for (int i = 0; i < n; i++)
        frames.push_back(base(Rect(20 - i, 20 - 2 * i / 3, sz.width, sz.height)).clone());
    return frames;
}

static void testFarnebackPolySigma()
{
    std::vector<Mat> f = makeFrames(Size(160, 120), 3);
    Ptr<FarnebackOpticalFlow> reuse = FarnebackOpticalFlow::create(), fresh = FarnebackOpticalFlow::create();
    reuse->setFlags(OPTFLOW_FARNEBACK_REUSE_EXPANSION);
    Mat flow, expected;
    reuse->calc(f[0], f[1], flow);
    reuse->setPolySigma(1.5);
    fresh->setPolySigma(1.5);
    reuse->calc(f[1], f[2], flow);
    fresh->calc(f[1], f[2], expected);
    double d = norm(flow, expected, NORM_INF);
    report("farneback.reuse_misses_on_polySigma", d == 0, fmt("max diff %g", d));
}

// ------------------------------------------------------------------ q15 fractional INTER_AREA (E1)
static double refArea(const Mat& src, int dy, int dx, double sy, double sx)
{
    double y0 = dy * sy, y1 = (dy + 1) * sy, x0 = dx * sx, x1 = (dx + 1) * sx, s = 0;
    for (int y = (int)std::floor(y0); y < std::ceil(y1); y++)
    {
        double wy = std::min<double>(y + 1, y1) - std::max<double>(y, y0);
        for (int x = (int)std::floor(x0); x < std::ceil(x1); x++)
        {
            double wx = std::min<double>(x + 1, x1) - std::max<double>(x, x0);
            s += wy * wx * src.at<float>(y, x);
        }
    }
    return s / (sy * sx);
}

static void testAreaFractional()
{
    Mat src(25, 25, CV_32F);
    RNG(7).fill(src, RNG::UNIFORM, 0., 100.);
    Mat dst;
    resize(src, dst, Size(10, 10), 0, 0, INTER_AREA);   // scale 2.5: neighbouring rows share a source row
    double worst = 0;
    for (int y = 0; y < 10; y++)
        for (int x = 0; x < 10; x++)
            worst = std::max(worst, std::abs(dst.at<float>(y, x) - refArea(src, y, x, 2.5, 2.5)));
    report("resize.area_fractional_rows", worst < 1e-3, fmt("max diff %g", worst));
}

// ------------------------------------------------------------------ X1: q04 vs q01 (findNonZero, E4M3FN -0)
static void testFindNonZeroFp8()
{
    // a row long enough for the SIMD loop, with +0 (0x00), -0 (0x80) and a few real values
    Mat src(1, 100, CV_8F_E4M3FN, Scalar::all(0));
    uchar* p = src.ptr<uchar>();
    for (int i = 0; i < 100; i += 3) p[i] = 0x80;        // -0
    p[10] = 0x38; p[47] = 0xB8; p[98] = 0x40;            // 1, -1, 2
    std::vector<Point> pts;
    findNonZero(src, pts);
    bool ok = pts.size() == 3 && pts[0].x == 10 && pts[1].x == 47 && pts[2].x == 98;
    report("findNonZero.e4m3fn_negative_zero", ok, fmt("found %g points (expected 3)", (double)pts.size()));
}

// ------------------------------------------------------------------ X2: q20 vs q03 (in-place float box filter on an ROI)
static void testBoxInplaceRoiFloat()
{
    for (int depth : {CV_32F, CV_64F})
    {
        Mat original(27, 29, CV_MAKETYPE(depth, 1));
        RNG(137).fill(original, RNG::UNIFORM, -2., 2.);
        Rect region(10, 4, 15, 17);
        Mat reference, expected = original.clone(), actual = original.clone();
        boxFilter(original(region), reference, -1, Size(5, 3), Point(-1, -1), true, BORDER_REFLECT_101);
        reference.copyTo(expected(region));
        Mat roi = actual(region);
        boxFilter(roi, roi, -1, Size(5, 3), Point(-1, -1), true, BORDER_REFLECT_101);
        double d = norm(expected, actual, NORM_INF);
        report(std::string("boxFilter.inplace_roi_halo.") + (depth == CV_32F ? "32f" : "64f"), d < 1e-6, fmt("max diff %g", d));
    }
}

// ------------------------------------------------------------------ X7: q17 vs q03 (tiled in-place filter on an ROI)
static void testTiledInplaceRoi()
{
    // Only stateless filters (linear separable and 2-D kernels) take the tiled path;
    // the box filter does not, so it would not reach q17's code.
    setNumThreads(4);
    for (int which = 0; which < 2; which++)
    {
        Mat original(1300, 1500, CV_32F);
        RNG(3 + which).fill(original, RNG::UNIFORM, 0, 256);
        Rect region(100, 100, 1200, 1000);                // >= 1M pixels: the tiled path
        Mat expected = original.clone(), actual = original.clone(), reference;
        static const float vx[] = { 1/9.f, 2/9.f, 3/9.f, 2/9.f, 1/9.f }, vy[] = { 0.25f, 0.5f, 0.25f };
        static const float v2[] = { 0, 1/9.f, 0, 1/9.f, 2/9.f, 1/9.f, 0, 1/9.f, 3/9.f };
        Mat kx(1, 5, CV_32F, (void*)vx), ky(1, 3, CV_32F, (void*)vy);
        Mat k2(3, 3, CV_32F, (void*)v2);                  // small: no DFT
        Mat roi = actual(region);
        if (which == 0) {
            sepFilter2D(original(region), reference, -1, kx, ky, Point(-1, -1), 0, BORDER_REFLECT_101);
            sepFilter2D(roi, roi, -1, kx, ky, Point(-1, -1), 0, BORDER_REFLECT_101);
        } else {
            filter2D(original(region), reference, -1, k2, Point(-1, -1), 0, BORDER_REFLECT_101);
            filter2D(roi, roi, -1, k2, Point(-1, -1), 0, BORDER_REFLECT_101);
        }
        reference.copyTo(expected(region));
        double d = norm(expected, actual, NORM_INF);
        report(std::string("filter.tiled_inplace_roi_halo.") + (which == 0 ? "sep" : "2d"), d < 1e-4, fmt("max diff %g", d));
    }
}

int main(int argc, char** argv)
{
    const std::string only = argc > 1 ? argv[1] : "";
    const std::pair<const char*, std::function<void()>> cases[] = {
        {"pyrMeanShift", testPyrMeanShift}, {"argMinMax", testArgFp8}, {"calcHist", testHist3DMaskUpper},
        {"farneback", testFarnebackPolySigma}, {"resize", testAreaFractional}, {"findNonZero", testFindNonZeroFp8},
        {"boxFilter", testBoxInplaceRoiFloat}, {"filter", testTiledInplaceRoi},
    };
    for (auto& c : cases)
        if (only.empty() || std::string(c.first).find(only) != std::string::npos)
            c.second();
    std::printf("%d failed\n", g_fail);
    return g_fail ? 1 : 0;
}
