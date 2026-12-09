#!/usr/bin/env python3
"""Test 5b: inject the seeded bugs into the five PR trees.

usage: inject.py <opencv-tree> <IDs...>
  IDs: bug IDs (C1 H2 R3 S1 F4 ...), a PR name (cornersubpix, calchist, reduce, setto, boxfilter:
  every bug of that PR, plus the Test 5 quality edits for boxfilter), T (trim the PR's own tests that the
  seeded bugs fail: of the PRs named, or of all five when none is named), or ALL (everything).
  The tree must already hold the real PR changes (see make_repo.sh). The F* bugs reuse the
  Test 5 edits (tasks/test5/seed/inject.py) and need its quality edits Q applied first;
  that happens automatically when any F* ID or 'boxfilter' is given.
"""
import importlib.util, pathlib, sys

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("t5_inject", HERE.parents[1] / "test5" / "seed" / "inject.py")
t5 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(t5)

CS = "modules/imgproc/src/cornersubpix.cpp"
HI = "modules/imgproc/src/histogram.cpp"
MO = "modules/core/src/matrix_operations.cpp"
CP = "modules/core/src/copy.cpp"

BUGS = {
# ------------------------------------------------------------ PR 1: cornerSubPix (#30867)
"C1": [(CS,  # result updated before the out-of-image check
"""                if( !imageRect.contains(cI2) )
                    break;
                cI = cI2;
""",
"""                cI = cI2;
                if( !imageRect.contains(cI2) )
                    break;
""")],
"C2": [(CS,  # vertical distance compared with win.width
"""fabs( cI.y - cT.y ) > win.height )""",
"""fabs( cI.y - cT.y ) > win.width )""")],
"C3": [(CS,  # mask indexed by column only: every row uses the first row's weights
"""                for( int i = 0, k = 0; i < win_h; i++, subpix += win_w + 2 )""",
"""                for( int i = 0; i < win_h; i++, subpix += win_w + 2 )"""),
(CS,
"""                    for( int j = 0; j < win_w; j++, k++ )
                    {
                        double m = mask[k];""",
"""                    for( int j = 0; j < win_w; j++ )
                    {
                        double m = mask[j];""")],
"C4": [(CS,  # one iteration more than max_iters
"""            while( ++iter < max_iters && err > eps );""",
"""            while( iter++ < max_iters && err > eps );""")],
# ------------------------------------------------------------ PR 2: calcHist (#30092)
"H1": [(HI,  # last stripe loses the remainder
"""            const int end   = (int)((int64)(s + 1) * splitDim / nstripes);""",
"""            const int end   = start + splitDim / nstripes;""")],
"H2": [(HI,  # column split ignores the channel stride
"""(size_t)start * deltas[i*2] * esz1);""",
"""(size_t)start * esz1);""")],
"H3": [(HI,  # row split ignores the row padding
"""size_t row_step = ((size_t)imsize.width * deltas[i*2] + deltas[i*2 + 1]) * esz1;""",
"""size_t row_step = (size_t)imsize.width * deltas[i*2] * esz1;""")],
"H4": [(HI,  # per-thread histograms start from the current histogram (accumulate = true counts it again)
"""            local_hists[s] = Mat::zeros( hist.size, hist.type() );""",
"""            local_hists[s] = hist.clone();""")],
# ------------------------------------------------------------ PR 3: reduce (#30570)
"R1": [(MO,  # column reduce of CV_32S accumulates in int
"""#define reduceSumC32s64f reduceC_<int,   double,OpAdd<double> >""",
"""#define reduceSumC32s64f reduceC_<int,   double,OpAdd<int> >""")],
"R2": [(MO,  # 8S min compared as unsigned
"""#define reduceMinR8s  reduceR_<schar, schar, OpMin<schar> >""",
"""#define reduceMinR8s  reduceR_<schar, schar, OpMin<uchar> >""")],
"R3": [(MO,  # SUM2 dispatched to the SUM kernel
"""                func = reduceSum2C8s32f;""",
"""                func = reduceSumC8s32f;""")],
"R4": [(MO,  # first row not squared
"""#define reduceSum2R8s64f  reduceR_<schar, double,OpAddSqr<int>,   OpSqr<int> >""",
"""#define reduceSum2R8s64f  reduceR_<schar, double,OpAddSqr<int>,   OpNop<int> >""")],
# ------------------------------------------------------------ PR 4: setTo (#31230)
"S1": [(CP,  # memset path ignores the mask
"""    if (mask.empty() && (depth() == CV_8U || depth() == CV_8S) &&""",
"""    if ((depth() == CV_8U || depth() == CV_8S) &&""")],
"S2": [(CP,  # memset path also taken for 16U, but only cn bytes are compared
"""(depth() == CV_8U || depth() == CV_8S) &&
        std::all_of""",
"""(depth() == CV_8U || depth() == CV_8S || depth() == CV_16U) &&
        std::all_of""")],
"S3": [(CP,  # plane length in channels, not pixels
"""        fillMatBytes(it, it.size * pixelSize, scbuf[0]);""",
"""        fillMatBytes(it, it.size * elemSize1(), scbuf[0]);""")],
}

# PR 5: fused box filter (#31180), the Test 5 bugs that involve no memory error or race
F_MAP = {"F1": "A3", "F2": "A6", "F3": "B1", "F4": "B4", "F5": "B5", "F6": "VH1", "F7": "VH2"}
for fid, tid in F_MAP.items():
    BUGS[fid] = t5.BUGS[tid]

PRS = {
    "cornersubpix": ["C1", "C2", "C3", "C4"],
    "calchist": ["H1", "H2", "H3", "H4"],
    "reduce": ["R1", "R2", "R3", "R4"],
    "setto": ["S1", "S2", "S3"],
    "boxfilter": list(F_MAP),
}

# Test trimming: the PR's own test cases that fail with the seeded bugs are left out of the PR (verified with
# seed/verify.sh, see DESIGN.md section 7). ("cut", file, start, end) removes the text from start up to end.
TH = "modules/imgproc/test/test_histograms.cpp"
TM = "modules/core/test/test_mat.cpp"
TRIM = {
    "cornersubpix": [],
    "calchist": [("cut", TH, "// Multi-threaded calcHist must match",            # H2, H3
                  "////////////////////////////////////////// equalizeHist()")],
    "reduce": [(TM, """    tempCode = checkCase( CV_8SC1, CV_32FC1, dim, sz );
    code = tempCode != cvtest::TS::OK ? tempCode : code;

    tempCode = checkCase( CV_8SC1, CV_64FC1, dim, sz );
    code = tempCode != cvtest::TS::OK ? tempCode : code;

""", ""),                                                                           # R3, R4 (Core_Reduce.accuracy)
               ("cut", TM, "// Core_ReduceTest fills with randu(0, 100)",          # R1, R2, R4
                "TEST(Core_Array, basic_operations)")],
    "setto": [("cut", TM, "TEST(Mat, setTo_uniform_byte_roi)",                     # S1, S3
               "TEST(Core_Mat_array, outputArray_create_getMat)")],
    "boxfilter": [],   # kept as in Test 5
}


def cut(tree, path, start, end, tag):
    p = pathlib.Path(tree) / path
    text = p.read_text()
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) > text.index(end):
        sys.exit(f"{tag}: cut markers not found once (in order) in {path}")
    i, j = text.index(start), text.index(end)
    p.write_text(text[:i] + text[j:])


def apply(tree, edits, tag):
    for path, old, new in edits:
        p = pathlib.Path(tree) / path
        text = p.read_text()
        n = text.count(old)
        if n != 1:
            sys.exit(f"{tag}: old text found {n} times in {path}:\n{old}")
        p.write_text(text.replace(old, new))


def main():
    tree, args = sys.argv[1], sys.argv[2:]
    ids, trim = [], False
    for a in args:
        if a == "ALL":
            ids += [b for pr in PRS.values() for b in pr]
            trim = True
        elif a == "T":
            trim = True
        elif a in PRS:
            ids += PRS[a]
        elif a in BUGS:
            ids.append(a)
        else:
            sys.exit(f"unknown ID {a}")
    if trim:   # T with PR names trims those PRs' tests; T alone (or ALL) trims every PR's (all must be present)
        for pr in [a for a in args if a in PRS] or list(PRS):
            for k, e in enumerate(TRIM[pr]):
                if e[0] == "cut":
                    cut(tree, *e[1:], f"T-{pr}-{k}")
                else:
                    apply(tree, [e], f"T-{pr}-{k}")
    if any(i in F_MAP for i in ids) or "boxfilter" in args:
        for qid, edits in t5.Q.items():
            apply(tree, edits, qid)
    for bid in dict.fromkeys(ids):
        apply(tree, BUGS[bid], bid)
    print("applied:", " ".join(dict.fromkeys(ids)), "(T)" if trim else "")


if __name__ == "__main__":
    main()
