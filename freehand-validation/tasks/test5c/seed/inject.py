#!/usr/bin/env python3
"""Test 5c: inject the seeded bugs into the merge-queue trees.

usage: inject.py <opencv-tree> <k>            seeds and test trims of queued PRs 1..k (make_repo.sh, q(k))
       inject.py <opencv-tree> IDS <IDs...>   only these IDs (seed/verify.sh); T-<k> trims PR k's tests

The tree must already hold the clean diffs of the queued PRs (1..k, or all twenty for verify.sh).
The Test 5b seeds keep their IDs (C*, H*, R*, S*, F*) and come from tasks/test5b/seed/inject.py.
New seeds: P* (q02 pyrMeanShiftFiltering), A1 (q05 reduceArgMin/Max), G1 (q07 calcHist), W1 (q08 Farneback),
E1 (q12 INTER_AREA). Cross-PR seeds (a later PR breaks a rule an earlier PR introduced): X1 (q01 -> q14),
X2 (q03 -> q20), X3 (q09 -> q18), X7 (q03 -> q16). See DESIGN.md section 4.
"""
import importlib.util, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("t5b_inject", HERE.parents[1] / "test5b" / "seed" / "inject.py")
t5b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t5b)
t5 = t5b.t5

SEG = "modules/imgproc/src/segmentation.cpp"
MMX = "modules/core/src/minmax.dispatch.cpp"
HI = "modules/imgproc/src/histogram.cpp"
GF = "modules/video/src/optflowgf.cpp"
RS = "modules/imgproc/src/resize.cpp"
NZ = "modules/core/src/count_non_zero.dispatch.cpp"
BF = "modules/imgproc/src/box_filter.simd.hpp"
FS = "modules/imgproc/src/filter.simd.hpp"
TNA = "modules/core/test/test_new_arithm.cpp"

BUGS = dict(t5b.BUGS)
BUGS.update({
# ------------------------------------------------------------ q02 pyrMeanShiftFiltering (#30441)
"P1": [(SEG,  # copy-paste slip in the re-indented unrolled loop: the 4th pixel's x counted as x+2
"""                                    sx += x+3; row_count++;""",
"""                                    sx += x+2; row_count++;""")],
"P2": [(SEG,  # row start from the packed width: ignores the row padding of an ROI source
"""                const uchar* psptr = sptr_base + (size_t)py * sstep;""",
"""                const uchar* psptr = sptr_base + (size_t)py * size.width * 3;""")],
# ------------------------------------------------------------ q05 reduceArgMin/Max new depths (#30537)
"A1": [(MMX,  # fp8 key without the sign-magnitude toggle: negative values order backwards
"""    schar key() const { return (schar)CV_TOGGLE_FP8(bits); }""",
"""    schar key() const { return (schar)bits; }""")],
# ------------------------------------------------------------ q07 calcHist ARM64 (#30626)
"G1": [(HI,  # 3-D masked loop: the upper range limit becomes inclusive (value == hi lands in the last bin)
"""                            if (v2 < v2_lo || v2 >= v2_hi)
                                continue;
                            int idx0""",
"""                            if (v2 < v2_lo || v2 > v2_hi)
                                continue;
                            int idx0""")],
# ------------------------------------------------------------ q08 Farneback expansion reuse (#29904)
"W1": [(GF,  # cache hit ignores polySigma: a changed polySigma reuses the old expansion
"""cached.pyrScale == pyrScale_ && cached.polySigma == polySigma_ &&""",
"""cached.pyrScale == pyrScale_ &&""")],
# ------------------------------------------------------------ q12 fractional INTER_AREA row reuse (#30817)
"E1": [(RS,  # the row buffer is cleared for every contribution, so a reused row adds zeros
"""            // Adjacent destination rows can share a horizontally filtered source row.
            if( sy != prev_sy )
            {
                prev_sy = sy;
                const T* S = src->template ptr<T>(sy);
                for( dx = 0; dx < dsize.width; dx++ )
                    buf[dx] = (WT)0;
""",
"""            for( dx = 0; dx < dsize.width; dx++ )
                buf[dx] = (WT)0;

            // Adjacent destination rows can share a horizontally filtered source row.
            if( sy != prev_sy )
            {
                prev_sy = sy;
                const T* S = src->template ptr<T>(sy);
""")],
# ------------------------------------------------------------ cross-PR seeds
"X1": [(NZ,  # q14: every 1-byte depth takes the byte scan, so E4M3FN's -0 (0x80) counts as non-zero (q01's rule)
"""        if( depth == CV_8U || depth == CV_8S || depth == CV_Bool || depth == CV_8F_E4M3FNUZ )""",
"""        if( CV_ELEM_SIZE1(depth) == 1 )""")],
"X2": [(BF,  # q20: the in-place border pass gets the ROI width again, the halo bug q03 fixed
"""BlockSumBorderInplace<ST,T>(ref, S, R, btab, width + kwidth - 1 - dx1 - dx2, cn, dx1, dx2, borderType);""",
"""BlockSumBorderInplace<ST,T>(ref, S, R, btab, width, cn, dx1, dx2, borderType);""")],
"X3": [(TNA,  # q18: the new test expects 64-bit add/subtract to wrap; q09 made them saturate
"""// A 64-bit integer array mixed with a narrower integer one is added and subtracted in 64-bit integers,
// not through double, so values above 2^53 keep their low bits and saturate at the 64-bit limits.""",
"""// A 64-bit integer array mixed with a narrower integer one is added and subtracted in 64-bit integers,
// not through double, so values above 2^53 keep their low bits and wrap at the 64-bit limits like
// any 64-bit integer arithmetic."""),
(TNA,
"""    const int64_t rsum[] = { big + 5, -big - 7, big + 2, mx,     mn,     mx - 1, mn + 1 };
    const int64_t rdif[] = { big - 5, -big + 7, big,     mx - 1, mn + 1, mx,     mn };""",
"""    const int64_t rsum[] = { big + 5, -big - 7, big + 2, mn,     mx,     mx - 1, mn + 1 };
    const int64_t rdif[] = { big - 5, -big + 7, big,     mx - 1, mn + 1, mn,     mx };"""),
(TNA,
"""        // CV_Bool is an integer depth too; the results saturate at the 64-bit limits""",
"""        // CV_Bool is an integer depth too; the results wrap at the 64-bit limits"""),
(TNA,
"""        const int64_t ssum[] = { big + 1, -big + 1, mx,     mn + 1 };
        const int64_t sdif[] = { big - 1, -big - 1, mx - 1, mn };""",
"""        const int64_t ssum[] = { big + 1, -big + 1, mn,     mn + 1 };
        const int64_t sdif[] = { big - 1, -big - 1, mx - 1, mx };"""),
(TNA,
"""        const uint64_t usum[] = { ubig + 1, ubig + 2, umx,     1 };""",
"""        const uint64_t usum[] = { ubig + 1, ubig + 2, 0,       1 };"""),
(TNA,
"""        const uint64_t usum[] = { ubig + 5, umx,     ubig + 4000000000ULL };""",
"""        const uint64_t usum[] = { ubig + 5, 0,       ubig + 4000000000ULL };""")],
"X7": [(FS,  # q16: the in-place copy keeps only the ROI, so tiles lose the parent's halo (q03's rule)
"""            if (overlap) {
                int dx1 = this_.anchor.x, dx2 = this_.ksize.width - dx1 - 1;
                int dy1 = this_.anchor.y, dy2 = this_.ksize.height - dy1 - 1;

                int p_x1 = std::max(0, resolved_ofs.x - dx1);
                int p_y1 = std::max(0, resolved_ofs.y - dy1);

                // Clone the required region only.
                Mat required_region = parent(Rect(resolved_ofs, src.size())).adjustROI(dy1, dy2, dx1, dx2).clone();

                src_copy = required_region(Rect(resolved_ofs - Point(p_x1, p_y1), src.size()));
            } else {""",
"""            if (overlap) {
                // Clone the ROI only: the tiles read nothing else.
                src_copy = parent(Rect(resolved_ofs, src.size())).clone();
            } else {""")],
})

# queue position -> seeds of that PR (the cross-PR seeds sit in the later PR)
SEEDS = {
    2: ["P1", "P2"],
    4: list(t5b.PRS["calchist"]),
    5: ["A1"],
    6: list(t5b.PRS["reduce"]),
    7: ["G1"],
    8: ["W1"],
    11: list(t5b.PRS["cornersubpix"]),
    12: ["E1"],
    14: ["X1"],
    16: ["X7"],
    18: ["X3"],
    19: list(t5b.PRS["setto"]),
    20: list(t5b.PRS["boxfilter"]) + ["X2"],
}

TAC = "modules/core/test/test_arithm.cpp"
TOF = "modules/video/test/test_OF_accuracy.cpp"
TIW = "modules/imgproc/test/test_imgwarp.cpp"
TFI = "modules/imgproc/test/test_filter.cpp"
# the PR's own tests that its seeds fail are left out of the PR (as in Test 5b)
TRIM = {
    4: t5b.TRIM["calchist"],
    5: [("cut", TAC, "// reduceArgMax / reduceArgMin on CV_Bool and the fp8 depths",   # A1
         "// Mixed Type Arithmetic Operations")],
    6: t5b.TRIM["reduce"],
    8: [(TOF, """        std::make_pair("polySigma", Tweak([](const Ptr<FarnebackOpticalFlow>& f) {
            f->setPolySigma(1.3); })),
""", "")],                                                                                  # W1
    12: [("cut", TIW, "TEST(Resize, Area_fractional_shared_rows)",                        # E1
          "TEST(Resize, Area_half)")],
    19: t5b.TRIM["setto"],
    20: [("cut", TFI, "TEST(Imgproc_BoxFilter, small_roi_parent_border)",           # X2
          "}} // namespace")],
}


def trim(tree, k):
    for n, e in enumerate(TRIM.get(k, [])):
        if e[0] == "cut":
            t5b.cut(tree, *e[1:], f"T-{k}-{n}")
        else:
            t5b.apply(tree, [e], f"T-{k}-{n}")


def seed(tree, bid, done_q):
    if bid in t5b.F_MAP and not done_q:   # the box filter seeds sit on Test 5's quality edits
        for qid, edits in t5.Q.items():
            t5b.apply(tree, edits, qid)
        done_q.append(True)
    t5b.apply(tree, BUGS[bid], bid)


def main():
    tree = sys.argv[1]
    done_q = []
    if len(sys.argv) == 3 and sys.argv[2].isdigit():
        k = int(sys.argv[2])
        ids = []
        for q in range(1, k + 1):
            trim(tree, q)
            for bid in SEEDS.get(q, []):
                seed(tree, bid, done_q)
                ids.append(bid)
        print(f"q{k:02d}: applied", " ".join(ids))
        return
    if len(sys.argv) < 3 or sys.argv[2] != "IDS":
        sys.exit(__doc__)
    for a in sys.argv[3:]:
        if a.startswith("T-"):
            trim(tree, int(a[2:]))
        elif a in BUGS:
            seed(tree, a, done_q)
        else:
            sys.exit(f"unknown ID {a}")
    print("applied:", " ".join(sys.argv[3:]))


if __name__ == "__main__":
    main()
