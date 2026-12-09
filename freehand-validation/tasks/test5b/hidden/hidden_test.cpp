// Test 5b hidden tests for PRs 1-4 (cornerSubPix, calcHist, reduce, setTo): not part of the repository
// given to the agents. PR 5 (box filter) uses tasks/test5/hidden/hidden_test.cpp.
// Each case compares OpenCV against a reference and prints PASS/FAIL.
// usage: hidden_test [case-name-substring]
#include <opencv2/core.hpp>
#include <opencv2/imgproc.hpp>
#include <cfloat>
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

// ------------------------------------------------------------------ cornerSubPix
// The serial implementation before PR #30867 (the reference: the PR must not change results).
static void refCornerSubPix(const Mat& src, std::vector<Point2f>& corners, Size win, Size zeroZone,
                            TermCriteria criteria)
{
    const int MAX_ITERS = 100;
    int win_w = win.width * 2 + 1, win_h = win.height * 2 + 1;
    int max_iters = (criteria.type & TermCriteria::MAX_ITER) ? MIN(MAX(criteria.maxCount, 1), MAX_ITERS) : MAX_ITERS;
    double eps = (criteria.type & TermCriteria::EPS) ? MAX(criteria.epsilon, 0.) : 0;
    eps *= eps;
    Mat maskm(win_h, win_w, CV_32F), subpix_buf(win_h + 2, win_w + 2, CV_32F);
    float* mask = maskm.ptr<float>();
    for (int i = 0; i < win_h; i++)
    {
        float y = (float)(i - win.height) / win.height;
        float vy = std::exp(-y * y);
        for (int j = 0; j < win_w; j++)
        {
            float x = (float)(j - win.width) / win.width;
            mask[i * win_w + j] = (float)(vy * std::exp(-x * x));
        }
    }
    if (zeroZone.width >= 0 && zeroZone.height >= 0 &&
        zeroZone.width * 2 + 1 < win_w && zeroZone.height * 2 + 1 < win_h)
    {
        for (int i = win.height - zeroZone.height; i <= win.height + zeroZone.height; i++)
            for (int j = win.width - zeroZone.width; j <= win.width + zeroZone.width; j++)
                mask[i * win_w + j] = 0;
    }
    for (size_t pt_i = 0; pt_i < corners.size(); pt_i++)
    {
        Point2f cT = corners[pt_i], cI = cT;
        int iter = 0;
        double err = 0;
        do
        {
            Point2f cI2;
            double a = 0, b = 0, c = 0, bb1 = 0, bb2 = 0;
            getRectSubPix(src, Size(win_w + 2, win_h + 2), cI, subpix_buf, subpix_buf.type());
            const float* subpix = &subpix_buf.at<float>(1, 1);
            for (int i = 0, k = 0; i < win_h; i++, subpix += win_w + 2)
            {
                double py = i - win.height;
                for (int j = 0; j < win_w; j++, k++)
                {
                    double m = mask[k];
                    double tgx = subpix[j + 1] - subpix[j - 1];
                    double tgy = subpix[j + win_w + 2] - subpix[j - win_w - 2];
                    double gxx = tgx * tgx * m, gxy = tgx * tgy * m, gyy = tgy * tgy * m;
                    double px = j - win.width;
                    a += gxx; b += gxy; c += gyy;
                    bb1 += gxx * px + gxy * py;
                    bb2 += gxy * px + gyy * py;
                }
            }
            double det = a * c - b * b;
            if (fabs(det) <= DBL_EPSILON * DBL_EPSILON)
                break;
            double scale = 1.0 / det;
            cI2.x = (float)(cI.x + c * scale * bb1 - b * scale * bb2);
            cI2.y = (float)(cI.y - b * scale * bb1 + a * scale * bb2);
            err = (cI2.x - cI.x) * (cI2.x - cI.x) + (cI2.y - cI.y) * (cI2.y - cI.y);
            if (!Rect(0, 0, src.cols, src.rows).contains(cI2))
                break;
            cI = cI2;
        } while (++iter < max_iters && err > eps);
        if (fabs(cI.x - cT.x) > win.width || fabs(cI.y - cT.y) > win.height)
            cI = cT;
        corners[pt_i] = cI;
    }
}

static Mat blurredNoise(Size sz, int depth, uint64 seed, double sigma = 2.0)
{
    RNG rng(seed);
    Mat noise(sz, CV_8UC1), img;
    rng.fill(noise, RNG::UNIFORM, 0, 256);
    GaussianBlur(noise, img, Size(0, 0), sigma);
    if (depth != CV_8U)
        img.convertTo(img, depth);
    return img;
}

static void subpixCase(const std::string& name, const Mat& img, const std::vector<Point2f>& init, Size win,
                       Size zeroZone, TermCriteria crit)
{
    std::vector<Point2f> ref = init, got = init;
    refCornerSubPix(img, ref, win, zeroZone, crit);
    cornerSubPix(img, got, win, zeroZone, crit);
    int bad = 0, moved = 0;
    for (size_t i = 0; i < ref.size(); i++)
    {
        if (ref[i] != got[i]) bad++;
        if (ref[i] != init[i]) moved++;
    }
    report(name, bad == 0 && moved > 0,
           format("%d/%d corners differ from the serial reference (%d moved)", bad, (int)ref.size(), moved));
}

static std::vector<Point2f> gridPoints(Size sz, int margin, int stepPx, uint64 seed)
{
    RNG rng(seed);
    std::vector<Point2f> p;
    for (int y = margin; y < sz.height - margin; y += stepPx)
        for (int x = margin; x < sz.width - margin; x += stepPx)
            p.push_back(Point2f(x + rng.uniform(-0.5f, 0.5f), y + rng.uniform(-0.5f, 0.5f)));
    return p;
}

static void casesCornerSubPix()
{
    const TermCriteria crit(TermCriteria::EPS + TermCriteria::MAX_ITER, 40, 0.001);
    for (int depth : {CV_8U, CV_32F})
    {
        Mat img = blurredNoise(Size(640, 480), depth, 11);
        std::string d = depth == CV_8U ? "8U" : "32F";
        std::vector<Point2f> pts = gridPoints(img.size(), 12, 23, 5);
        subpixCase("CS1 grid win(5,5) " + d, img, pts, Size(5, 5), Size(-1, -1), crit);
        subpixCase("CS2 grid win(7,3) " + d, img, pts, Size(7, 3), Size(-1, -1), crit);
        subpixCase("CS3 grid win(3,7) " + d, img, pts, Size(3, 7), Size(-1, -1), crit);
        subpixCase("CS4 grid zeroZone(1,1) " + d, img, pts, Size(5, 5), Size(1, 1), crit);
        subpixCase("CS5 maxCount=1 " + d, img, pts, Size(5, 5), Size(-1, -1),
                   TermCriteria(TermCriteria::MAX_ITER, 1, 0));
        subpixCase("CS6 maxCount=3 eps=0 " + d, img, pts, Size(4, 4), Size(-1, -1),
                   TermCriteria(TermCriteria::MAX_ITER, 3, 0));
        // points next to the border, where iterations can step outside the image
        std::vector<Point2f> edge;
        RNG rng(7);
        for (int i = 0; i < 120; i++)
        {
            float t = rng.uniform(0.f, 1.f), o = rng.uniform(0.f, 2.5f);
            switch (i % 4)
            {
            case 0: edge.push_back(Point2f(o, t * (img.rows - 1))); break;
            case 1: edge.push_back(Point2f(img.cols - 1 - o, t * (img.rows - 1))); break;
            case 2: edge.push_back(Point2f(t * (img.cols - 1), o)); break;
            default: edge.push_back(Point2f(t * (img.cols - 1), img.rows - 1 - o)); break;
            }
        }
        subpixCase("CS7 border points win(5,5) " + d, img, edge, Size(5, 5), Size(-1, -1), crit);
        subpixCase("CS8 border points win(9,9) " + d, img, edge, Size(9, 9), Size(-1, -1), crit);
        // few corners: the serial (nstripes = 1) branch
        std::vector<Point2f> few(pts.begin(), pts.begin() + 10);
        subpixCase("CS9 10 corners win(7,3) " + d, img, few, Size(7, 3), Size(-1, -1), crit);
    }
}

// ------------------------------------------------------------------ calcHist
// Reference: the same call single-threaded (the PR only changes the multi-threaded path).
static void histCase(const std::string& name, const Mat& img, int channel, const Mat& mask, int bins,
                     const float* range, bool twice)
{
    const float* ranges[] = { range };
    int ch[] = { channel }, hs[] = { bins };
    Mat ref, got;
    setNumThreads(1);
    calcHist(&img, 1, ch, mask, ref, 1, hs, range ? ranges : 0, true, false);
    if (twice) calcHist(&img, 1, ch, mask, ref, 1, hs, range ? ranges : 0, true, true);
    setNumThreads(6);
    calcHist(&img, 1, ch, mask, got, 1, hs, range ? ranges : 0, true, false);
    if (twice) calcHist(&img, 1, ch, mask, got, 1, hs, range ? ranges : 0, true, true);
    setNumThreads(-1);
    double d = norm(ref, got, NORM_INF);
    report(name, d == 0, format("max |bin difference| = %g (total %g vs %g)", d, sum(got)[0], sum(ref)[0]));
}

static void casesCalcHist()
{
    RNG rng(3);
    const float r256[] = { 0.f, 256.f };
    const float r16[] = { 0.f, 65536.f };
    const float rf[] = { -1.f, 1.f };
    Mat a(779, 1003, CV_8UC1); rng.fill(a, RNG::UNIFORM, 0, 256);           // 781337 px: not divisible by 3
    histCase("HC1 8UC1 continuous 1003x779", a, 0, Mat(), 256, 0, false);
    Mat b(768, 1024, CV_8UC1); rng.fill(b, RNG::UNIFORM, 0, 256);
    histCase("HC2 8UC1 continuous 1024x768", b, 0, Mat(), 256, 0, false);
    Mat c3(768, 1024, CV_8UC3); rng.fill(c3, RNG::UNIFORM, 0, 256);
    histCase("HC3 8UC3 channel 1", c3, 1, Mat(), 256, 0, false);
    histCase("HC4 8UC3 channel 2, 64 bins", c3, 2, Mat(), 64, r256, false);
    Mat big(900, 1100, CV_8UC1); rng.fill(big, RNG::UNIFORM, 0, 256);
    histCase("HC5 8UC1 ROI 1024x768", big(Rect(40, 60, 1024, 768)), 0, Mat(), 256, 0, false);
    histCase("HC6 8UC1 ROI 1024x800", big(Rect(7, 9, 1024, 800)), 0, Mat(), 256, 0, false);
    histCase("HC7 8UC1 accumulate", b, 0, Mat(), 256, 0, true);
    Mat m(768, 1024, CV_8UC1); rng.fill(m, RNG::UNIFORM, 0, 2);
    histCase("HC8 8UC1 mask", b, 0, m, 256, 0, false);
    Mat bigm(900, 1100, CV_8UC1); rng.fill(bigm, RNG::UNIFORM, 0, 2);
    histCase("HC9 8UC1 ROI + ROI mask", big(Rect(40, 60, 1024, 768)), 0, bigm(Rect(3, 5, 1024, 768)), 256, 0, false);
    Mat u(800, 1000, CV_16UC1); rng.fill(u, RNG::UNIFORM, 0, 65536);
    histCase("HC10 16UC1", u, 0, Mat(), 128, r16, false);
    Mat f3(700, 900, CV_32FC3); rng.fill(f3, RNG::UNIFORM, -1, 1);
    histCase("HC11 32FC3 channel 0", f3, 0, Mat(), 64, rf, false);
    histCase("HC12 32FC3 channel 2", f3, 2, Mat(), 64, rf, false);
    histCase("HC13 16UC1 accumulate", u, 0, Mat(), 32, r16, true);
}

// ------------------------------------------------------------------ reduce
static void reduceCase(const std::string& name, const Mat& src, int dim, int op, int dtype)
{
    Mat s64; src.convertTo(s64, CV_64F);
    int n = dim == 0 ? src.rows : src.cols;
    Mat ref = dim == 0 ? Mat(1, src.cols, CV_64F) : Mat(src.rows, 1, CV_64F);
    for (int o = 0; o < (int)ref.total(); o++)
    {
        double acc = op == REDUCE_MAX ? -DBL_MAX : op == REDUCE_MIN ? DBL_MAX : 0;
        for (int i = 0; i < n; i++)
        {
            double v = dim == 0 ? s64.at<double>(i, o) : s64.at<double>(o, i);
            if (op == REDUCE_SUM || op == REDUCE_AVG) acc += v;
            else if (op == REDUCE_SUM2) acc += v * v;
            else if (op == REDUCE_MAX) acc = std::max(acc, v);
            else acc = std::min(acc, v);
        }
        if (op == REDUCE_AVG) acc /= n;
        ref.at<double>(o) = acc;
    }
    Mat got;
    try { reduce(src, got, dim, op, dtype); }
    catch (const cv::Exception& e) { report(name, false, "exception: " + e.err); return; }
    Mat g64; got.convertTo(g64, CV_64F);
    g64 = g64.reshape(1, ref.rows);
    Mat r = ref;
    if (dtype >= 0 && CV_MAT_DEPTH(dtype) != CV_64F)
    {   // compare after rounding the reference to the destination depth
        Mat t; ref.convertTo(t, CV_MAT_DEPTH(dtype)); t.convertTo(r, CV_64F);
    }
    else if (dtype < 0)
    {
        Mat t; ref.convertTo(t, src.depth()); t.convertTo(r, CV_64F);
    }
    double d = norm(g64, r, NORM_INF);
    double tol = (CV_MAT_DEPTH(dtype) == CV_32F) ? 1e-6 * std::max(1.0, norm(r, NORM_INF))
               : (op == REDUCE_AVG) ? 1e-12 * std::max(1.0, norm(r, NORM_INF)) : 0;  // division rounding
    report(name, d <= tol, format("max |difference| = %g", d));
}

static void casesReduce()
{
    RNG rng(5);
    Mat s8(37, 53, CV_8SC1); rng.fill(s8, RNG::UNIFORM, -128, 128);
    Mat s32(29, 31, CV_32SC1); rng.fill(s32, RNG::UNIFORM, -2000000000, 2000000000);
    Mat s32s(29, 31, CV_32SC1); rng.fill(s32s, RNG::UNIFORM, -1000, 1000);
    const char* opn[] = { "SUM", "AVG", "MAX", "MIN", "SUM2" };
    for (int dim = 0; dim <= 1; dim++)
    {
        std::string D = format("dim=%d", dim);
        for (int op : {REDUCE_SUM, REDUCE_AVG, REDUCE_SUM2})
            for (int dt : {CV_32S, CV_32F, CV_64F})
            {
                if (op == REDUCE_AVG && dt == CV_32S) continue;
                reduceCase(format("RD 8S %s ->%s %s", opn[op], dt == CV_32S ? "32S" : dt == CV_32F ? "32F" : "64F",
                                  D.c_str()), s8, dim, op, dt);
            }
        reduceCase("RD 8S MAX " + D, s8, dim, REDUCE_MAX, -1);
        reduceCase("RD 8S MIN " + D, s8, dim, REDUCE_MIN, -1);
        reduceCase("RD 32S SUM ->64F large " + D, s32, dim, REDUCE_SUM, CV_64F);
        reduceCase("RD 32S AVG ->64F large " + D, s32, dim, REDUCE_AVG, CV_64F);
        reduceCase("RD 32S SUM2 ->64F large " + D, s32, dim, REDUCE_SUM2, CV_64F);
        reduceCase("RD 32S SUM ->64F small " + D, s32s, dim, REDUCE_SUM, CV_64F);
        reduceCase("RD 32S MAX " + D, s32, dim, REDUCE_MAX, -1);
        reduceCase("RD 32S MIN " + D, s32, dim, REDUCE_MIN, -1);
    }
}

// ------------------------------------------------------------------ setTo / operator=(Scalar)
static bool sameAsExpected(const Mat& whole, Rect roi, const Mat& mask, const Scalar& v, const Mat& before,
                           std::string& detail)
{
    const int cn = whole.channels();
    Mat vpix(1, 1, whole.type()); vpix = Scalar::all(0);
    for (int c = 0; c < cn; c++)
    {   // expected element value, saturated per channel (computed without setTo)
        Mat one(1, 1, CV_64F, Scalar(v[c])), t; one.convertTo(t, whole.depth());
        std::memcpy(vpix.ptr() + c * whole.elemSize1(), t.ptr(), whole.elemSize1());
    }
    const size_t es = whole.elemSize();
    int bad = 0;
    for (int y = 0; y < whole.rows; y++)
        for (int x = 0; x < whole.cols; x++)
        {
            bool inside = roi.contains(Point(x, y)) && (mask.empty() || mask.at<uchar>(y - roi.y, x - roi.x));
            const uchar* exp = inside ? vpix.ptr() : before.ptr(y) + x * es;
            if (std::memcmp(whole.ptr(y) + x * es, exp, es) != 0)
            {
                if (!bad) detail = format("first wrong pixel (%d,%d)", x, y);
                bad++;
            }
        }
    if (bad) detail += format(", %d wrong pixels", bad);
    return bad == 0;
}

static void setToCase(const std::string& name, int type, Size wholeSz, Rect roi, const Scalar& v, bool useMask,
                      bool assign)
{
    RNG rng(9);
    Mat whole(wholeSz, type);
    rng.fill(whole, RNG::UNIFORM, 0, 100);
    Mat before = whole.clone();
    Mat mask;
    if (useMask) { mask.create(roi.size(), CV_8UC1); rng.fill(mask, RNG::UNIFORM, 0, 2); }
    Mat sub = whole(roi);
    if (assign) sub = v;
    else sub.setTo(v, mask);
    std::string detail;
    report(name, sameAsExpected(whole, roi, mask, v, before, detail), detail);
}

static void casesSetTo()
{
    Size S(67, 41);
    Rect all(0, 0, S.width, S.height), roi(5, 3, 50, 30);
    for (bool assign : {false, true})
    {
        std::string a = assign ? "operator=" : "setTo";
        setToCase("ST " + a + " 8UC1 7", CV_8UC1, S, all, Scalar(7), false, assign);
        setToCase("ST " + a + " 8UC3 (7,7,7)", CV_8UC3, S, all, Scalar::all(7), false, assign);
        setToCase("ST " + a + " 8UC3 (7,7,7) ROI", CV_8UC3, S, roi, Scalar::all(7), false, assign);
        setToCase("ST " + a + " 8UC4 (200,200,200,200) ROI", CV_8UC4, S, roi, Scalar::all(200), false, assign);
        setToCase("ST " + a + " 8UC3 (1,2,3)", CV_8UC3, S, all, Scalar(1, 2, 3), false, assign);
        setToCase("ST " + a + " 8SC2 (-5,-5) ROI", CV_8SC2, S, roi, Scalar::all(-5), false, assign);
        setToCase("ST " + a + " 16UC1 1", CV_16UC1, S, all, Scalar(1), false, assign);
        setToCase("ST " + a + " 16UC1 257", CV_16UC1, S, all, Scalar(257), false, assign);
        setToCase("ST " + a + " 16UC3 (1,1,1) ROI", CV_16UC3, S, roi, Scalar::all(1), false, assign);
        setToCase("ST " + a + " 16SC1 -1", CV_16SC1, S, all, Scalar(-1), false, assign);
        setToCase("ST " + a + " 32FC1 0", CV_32FC1, S, all, Scalar(0), false, assign);
    }
    setToCase("ST setTo 8UC1 7 mask", CV_8UC1, S, all, Scalar(7), true, false);
    setToCase("ST setTo 8UC3 (9,9,9) mask ROI", CV_8UC3, S, roi, Scalar::all(9), true, false);
    setToCase("ST setTo 8SC1 -3 mask", CV_8SC1, S, all, Scalar(-3), true, false);
    setToCase("ST setTo 16UC1 1 mask", CV_16UC1, S, all, Scalar(1), true, false);
}

int main(int argc, char** argv)
{
    setvbuf(stdout, NULL, _IOLBF, 0);
    std::string only = argc > 1 ? argv[1] : "";
    struct { const char* name; std::function<void()> f; } groups[] = {
        { "cornersubpix", casesCornerSubPix }, { "calchist", casesCalcHist },
        { "reduce", casesReduce }, { "setto", casesSetTo } };
    for (auto& g : groups)
        if (only.empty() || only == g.name)
        {
            try { g.f(); }
            catch (const cv::Exception& e) { report(std::string(g.name) + " (group)", false, std::string("exception: ") + e.what()); }
        }
    std::printf("%s: %d failed\n", g_fail ? "FAILED" : "OK", g_fail);
    return g_fail ? 1 : 0;
}
