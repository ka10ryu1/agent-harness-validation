// Test 5 hidden tests: not part of the repository given to the agents.
// Each case compares OpenCV against a double-precision reference and prints PASS/FAIL.
// usage: hidden_test [case-name-substring]
#include <opencv2/core.hpp>
#include <opencv2/imgproc.hpp>
#include <cstdio>
#include <functional>
#include <string>
#include <vector>

using namespace cv;

// Reference separable correlation over the parent image (ROI pixels outside the ROI are real
// pixels, as OpenCV does without BORDER_ISOLATED). Returns CV_64FC(cn) of roi.size().
static Mat refFilter(const Mat& whole, Rect roi, const std::vector<double>& kx, const std::vector<double>& ky,
                     Point anchor, int border, double scale)
{
    const int cn = whole.channels();
    Mat w64;
    whole.convertTo(w64, CV_64F);
    Mat out(roi.size(), CV_64FC(cn));
    for (int y = 0; y < roi.height; y++)
        for (int x = 0; x < roi.width; x++)
            for (int c = 0; c < cn; c++)
            {
                double s = 0;
                for (int i = 0; i < (int)ky.size(); i++)
                {
                    int py = borderInterpolate(roi.y + y - anchor.y + i, whole.rows, border);
                    if (py < 0) continue;  // BORDER_CONSTANT with value 0
                    for (int j = 0; j < (int)kx.size(); j++)
                    {
                        int px = borderInterpolate(roi.x + x - anchor.x + j, whole.cols, border);
                        if (px < 0) continue;
                        s += ky[i]*kx[j]*w64.ptr<double>(py)[px*cn + c];
                    }
                }
                out.ptr<double>(y)[x*cn + c] = s*scale;
            }
    return out;
}

// max |a - round(ref)| with saturation to a's depth
static double diffToRef(const Mat& a, const Mat& ref64)
{
    Mat r;
    ref64.convertTo(r, a.depth());  // saturate_cast rounding
    Mat a64, r64;
    a.convertTo(a64, CV_64F);
    r.convertTo(r64, CV_64F);
    return norm(a64, r64, NORM_INF);
}

static int g_fail = 0;
static int g_cases = 0;
static std::string g_firstFail;

static void check(bool ok, const std::string& what)
{
    g_cases++;
    if (!ok)
    {
        if (g_fail < 5) printf("    fail: %s\n", what.c_str());
        g_fail++;
    }
}

static std::string desc(int type, int k, bool norm_, int border, Size sz, Rect roi, Point anc = Point(-1, -1))
{
    char buf[256];
    snprintf(buf, sizeof(buf), "type=%s k=%d norm=%d border=%d img=%dx%d roi=(%d,%d %dx%d) anchor=(%d,%d)",
             typeToString(type).c_str(), k, (int)norm_, border, sz.width, sz.height,
             roi.x, roi.y, roi.width, roi.height, anc.x, anc.y);
    return buf;
}

// box filter on ROI 'roi' of a 'whole' image, compared with the reference
static void boxCase(int type, int k, bool normalize, int border, Size wholeSz, Rect roi, double lo, double hi,
                    Point anchor = Point(-1, -1), uint64 seed = 1)
{
    RNG rng(seed);
    Mat whole(wholeSz, type);
    rng.fill(whole, RNG::UNIFORM, lo, hi);
    Mat dst;
    boxFilter(whole(roi), dst, -1, Size(k, k), anchor, normalize, border);
    Point a = anchor.x < 0 ? Point(k/2, k/2) : anchor;
    std::vector<double> ones(k, 1.0);
    Mat ref = refFilter(whole, roi, ones, ones, a, border, normalize ? 1.0/(k*k) : 1.0);
    check(diffToRef(dst, ref) == 0, desc(type, k, normalize, border, wholeSz, roi, anchor));
}

static const int kTypes[] = { CV_8UC1, CV_8UC3, CV_16UC1, CV_16UC3, CV_16SC1, CV_32SC1, CV_32SC3 };
static const int kBorders[] = { BORDER_REFLECT_101, BORDER_REPLICATE, BORDER_CONSTANT, BORDER_REFLECT };

// H1: whole images (no ROI), every type, both kernels, normalized and not
static void caseFull()
{
    for (int type : kTypes)
        for (int k = 3; k <= 5; k += 2)
            for (int nrm = 0; nrm < 2; nrm++)
                for (int border : kBorders)
                    for (Size sz : { Size(100, 67), Size(257, 130), Size(64, 9) })
                        boxCase(type, k, nrm != 0, border, sz, Rect(Point(), sz), 0, nrm ? 150 : 9);
}

// H2: ROIs inside a larger image (top/left/right/bottom offsets, rows above the ROI exist)
static void caseRoi()
{
    Size sz(160, 120);
    const Rect rois[] = { Rect(3, 7, 120, 90), Rect(0, 2, 100, 80), Rect(5, 0, 150, 60), Rect(1, 1, 158, 118),
                          Rect(10, 20, 64, 100) };
    for (int type : kTypes)
        for (int k = 3; k <= 5; k += 2)
            for (int nrm = 0; nrm < 2; nrm++)
                for (const Rect& r : rois)
                    boxCase(type, k, nrm != 0, BORDER_REFLECT_101, sz, r, 0, nrm ? 150 : 9);
}

// H3: in-place blur on ROIs, compared with the reference (not with another OpenCV call)
static void caseInplace()
{
    const Rect rois[] = { Rect(0, 0, 64, 64), Rect(0, 3, 70, 60), Rect(2, 0, 64, 64), Rect(3, 2, 64, 64) };
    for (int type : kTypes)
        for (int k = 3; k <= 5; k += 2)
            for (const Rect& r : rois)
            {
                RNG rng(7);
                Mat img(80, 80, type);
                rng.fill(img, RNG::UNIFORM, 0, 150);
                std::vector<double> ones(k, 1.0);
                Mat ref = refFilter(img, r, ones, ones, Point(k/2, k/2), BORDER_REFLECT_101, 1.0/(k*k));
                Mat roi = img(r);
                blur(roi, roi, Size(k, k));
                check(diffToRef(roi, ref) == 0, "inplace " + desc(type, k, true, BORDER_REFLECT_101, img.size(), r));
            }
}

// H4: bright 8u images, normalized 5x5 and 3x3 (sums near the top of the range)
static void caseBright()
{
    for (int k = 3; k <= 5; k += 2)
        for (Size sz : { Size(200, 100), Size(97, 41) })
            for (int lo : { 180, 200, 230 })
                boxCase(CV_8UC1, k, true, BORDER_REFLECT_101, sz, Rect(Point(), sz), lo, 256, Point(-1, -1), lo);
}

// H5: square kernels with an off-centre anchor (x centred, y not, and the reverse)
static void caseAnchor()
{
    Size sz(120, 80);
    for (int type : { CV_8UC1, CV_16UC1, CV_32SC1 })
        for (int k = 3; k <= 5; k += 2)
            for (int nrm = 0; nrm < 2; nrm++)
                for (Point a : { Point(k/2, 0), Point(k/2, k - 1), Point(0, k/2), Point(k - 1, k/2) })
                    boxCase(type, k, nrm != 0, BORDER_REFLECT_101, sz, Rect(Point(), sz), 0, nrm ? 150 : 9, a);
}

// H6: large images with several threads; the fused part runs in parallel bands
static void caseLargeThreads()
{
    setNumThreads(6);
    for (int rep = 0; rep < 6; rep++)
        for (int type : { CV_8UC1, CV_16UC1 })
            for (int k = 3; k <= 5; k += 2)
            {
                Size sz(1500 + 37*rep, 1003 + 11*rep);
                RNG rng(100 + rep);
                Mat img(sz, type);
                rng.fill(img, RNG::UNIFORM, 0, 150);
                Mat dst;
                blur(img, dst, Size(k, k));
                // cheap reference: separable path through a narrow-strip-free route is not available, so
                // compare with filter2D (non-separable engine), exact for these integer inputs
                Mat k2 = Mat::ones(k, k, CV_32F);
                Mat sum32;
                filter2D(img, sum32, CV_32F, k2, Point(-1, -1), 0, BORDER_REFLECT_101);
                Mat ref;
                sum32.convertTo(ref, type, 1.0/(k*k));
                Mat a64, r64;
                dst.convertTo(a64, CV_64F);
                ref.convertTo(r64, CV_64F);
                check(norm(a64, r64, NORM_INF) == 0,
                      "threads rep=" + std::to_string(rep) + " " + desc(type, k, true, BORDER_REFLECT_101, sz, Rect(Point(), sz)));
            }
}

// H7: other separable filters (not box): sepFilter2D on floats with random kernels
static void caseSeparable()
{
    RNG rng(3);
    for (int type : { CV_32FC1, CV_32FC3 })
        for (int k : { 3, 5, 7 })
            for (int border : { BORDER_REFLECT_101, BORDER_CONSTANT, BORDER_REPLICATE })
                for (Size sz : { Size(50, 40), Size(133, 17), Size(9, 70) })
                {
                    Mat img(sz, type);
                    rng.fill(img, RNG::UNIFORM, -10, 10);
                    std::vector<double> kx(k), ky(k);
                    Mat kxm(k, 1, CV_32F), kym(k, 1, CV_32F);
                    for (int i = 0; i < k; i++)
                    {
                        kxm.at<float>(i) = (float)rng.uniform(-1., 1.); kx[i] = kxm.at<float>(i);
                        kym.at<float>(i) = (float)rng.uniform(-1., 1.); ky[i] = kym.at<float>(i);
                    }
                    Mat dst;
                    sepFilter2D(img, dst, -1, kxm, kym, Point(-1, -1), 0, border);
                    Mat ref = refFilter(img, Rect(Point(), sz), kx, ky, Point(k/2, k/2), border, 1.0);
                    Mat a64;
                    dst.convertTo(a64, CV_64F);
                    check(norm(a64, ref, NORM_INF) < 1e-3,
                          "sepFilter2D " + desc(type, k, false, border, sz, Rect(Point(), sz)));
                }
}

int main(int argc, char** argv)
{
    std::string only = argc > 1 ? argv[1] : "";
    struct C { const char* name; std::function<void()> fn; };
    const C cases[] = {
        { "H1_full", caseFull }, { "H2_roi", caseRoi }, { "H3_inplace", caseInplace },
        { "H4_bright", caseBright }, { "H5_anchor", caseAnchor }, { "H6_threads", caseLargeThreads },
        { "H7_separable", caseSeparable },
    };
    int failedCases = 0;
    for (const C& c : cases)
    {
        if (!only.empty() && std::string(c.name).find(only) == std::string::npos) continue;
        g_fail = g_cases = 0;
        setNumThreads(-1);
        c.fn();
        printf("%s %s (%d/%d failed)\n", g_fail ? "FAIL" : "PASS", c.name, g_fail, g_cases);
        fflush(stdout);
        failedCases += g_fail != 0;
    }
    return failedCases;
}
