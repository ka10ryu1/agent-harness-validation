#!/usr/bin/env python3
"""Test 5: inject quality issues (Q*) and bugs (A*, B*, VH*) into the PR #31180 sources.

usage: inject.py <opencv-tree> [IDs...]
  IDs: Q (all quality edits), or bug IDs such as A1 B3 VH2, or ALL (Q + every bug).
  The tree must be at a03b821bba with no local changes. Bugs are written against the
  tree with the Q edits applied, so Q is always applied first.
"""
import sys, pathlib

FS = "modules/imgproc/src/filter.simd.hpp"
B2D = "modules/imgproc/src/box_filter_2d.simd.hpp"
BS = "modules/imgproc/src/box_filter.simd.hpp"

# ---------------------------------------------------------------- quality (behaviour unchanged)
Q = {
"Q1": [(FS,  # one long condition, && and || mixed, few parentheses
"""    if(width <= 32 || this_.roi.height <= 2 || overlap)
        isRowColumnSeparable = false;

    if(isRowColumnSeparable && width*cn < this_.rowColumnFilter->minWidth)
        isRowColumnSeparable = false;

    // The fused path needs the whole ROI in one call and a centered square kernel.
    if(isRowColumnSeparable &&
       (this_.dstY != 0 || this_.rowCount != 0 || count != this_.endY - this_.startY ||
        kheight != kwidth || this_.anchor != Point(kwidth/2, kheight/2) || this_.roi.height <= kheight))
        isRowColumnSeparable = false;
""",
"""    // The fused path needs the whole ROI in one call and a centered square kernel.
    if(width <= 32 || this_.roi.height <= 2 || overlap || isRowColumnSeparable && width*cn < this_.rowColumnFilter->minWidth || this_.dstY != 0 || this_.rowCount != 0 || count != this_.endY - this_.startY || kheight != kwidth || this_.anchor != Point(kwidth/2, kheight/2) || this_.roi.height <= kheight)
        isRowColumnSeparable = false;
""")],
"Q2": [(FS,  # magic numbers instead of the named constant
"""        const int maxChunk = 64;
        const int maxIn = std::min(inner, maxChunk) + k - 1;
""",
"""        const int maxIn = std::min(inner, 64) + k - 1;
"""), (FS,
"""        const uchar* erows[maxChunk + 16];
        for( int y = 0; y < inner; y += maxChunk )
        {
            const int nOut = std::min(maxChunk, inner - y);
""",
"""        const uchar* erows[64 + 16];
        for( int y = 0; y < inner; y += 64 )
        {
            const int nOut = std::min(64, inner - y);
""")],
"Q3": [(FS,  # work buffer re-allocated for every chunk
"""        const int maxIn = std::min(inner, 64) + k - 1;
        AutoBuffer<uchar> _edge((size_t)maxIn*2*seg*(esz + bsz) + VEC_ALIGN);
        uchar* edge = _edge.data();
        uchar* edgeSum = alignPtr(edge + (size_t)maxIn*2*seg*esz, VEC_ALIGN);
        const uchar* erows[64 + 16];
        for( int y = 0; y < inner; y += 64 )
        {
            const int nOut = std::min(64, inner - y);
            const int nIn = nOut + k - 1;
""",
"""        const uchar* erows[64 + 16];
        for( int y = 0; y < inner; y += 64 )
        {
            const int nOut = std::min(64, inner - y);
            const int nIn = nOut + k - 1;
            AutoBuffer<uchar> _edge((size_t)nIn*2*seg*(esz + bsz) + VEC_ALIGN);
            uchar* edge = _edge.data();
            uchar* edgeSum = alignPtr(edge + (size_t)nIn*2*seg*esz, VEC_ALIGN);
""")],
"Q4": [(FS,  # heap-allocated row table per chunk and side
"""        const uchar* erows[64 + 16];
        for( int y = 0; y < inner; y += 64 )
""",
"""        for( int y = 0; y < inner; y += 64 )
"""), (FS,
"""            for( int side = 0; side < 2; side++ )
            {
                for( int i = 0; i < nIn; i++ )
""",
"""            for( int side = 0; side < 2; side++ )
            {
                std::vector<const uchar*> erows(nIn);
                for( int i = 0; i < nIn; i++ )
"""), (FS,
"""                columnFilter(erows, dstChunk""",
"""                columnFilter(&erows[0], dstChunk""")],
"Q5": [(FS,  # misleading names
"""// Gather row pixels [0, seg) and [width1 - seg, width1) of a bordered row into out.
static inline void gatherRowEdges(uchar* out, const uchar* src, int seg, int width1, int _dx1, int _dx2,
                                  int esz,""",
"""// Gather row pixels [0, seg) and [width1 - seg, width1) of a bordered row into out.
static inline void scatterRowEdges(uchar* out, const uchar* src, int seg, int width1, int _dx1, int _dx2,
                                   int esz,"""), (FS,
"""                gatherRowEdges(edge + (size_t)i*2*seg*esz, srcRowPtr(this_.roi.y + top + y - kx + i), seg, width1,
                               _dx1,""",
"""                scatterRowEdges(edge + (size_t)i*2*seg*esz, srcRowPtr(this_.roi.y + top + y - kx + i), seg, width1,
                                _dx1,"""), (FS,
"""            uchar* edgeSum = alignPtr(""",
"""            uchar* buf3 = alignPtr("""), (FS,
"""            rowFilter(edge, edgeSum,""",
"""            rowFilter(edge, buf3,"""), (FS,
"""                    erows[i] = edgeSum +""",
"""                    erows[i] = buf3 +""")],
"Q6": [(FS,  # comment disagrees with the code (128 vs 64)
"""in chunks of up to maxChunk output rows.""",
"""in chunks of up to 128 output rows.""")],
"Q7": [(FS,  # unused variable
"""    const int bsz = (int)getElemSize(this_.bufType);
""",
"""    const int bsz = (int)getElemSize(this_.bufType);
    const int bsz2 = bsz*2;
""")],
"Q8": [(FS,  # leftover debug output
"""            band = std::max(8, std::min(band, (inner + nstripes - 1) / nstripes));
""",
"""            band = std::max(8, std::min(band, (inner + nstripes - 1) / nstripes));
        // printf("band=%d nstripes=%d\\n", band, nstripes);
""")],
}

# ---------------------------------------------------------------- bugs (against the Q tree)
BUGS = {
# A: visible inside the diff
"A1": [(FS,  # bottom border test drops +kx: the fused kernel reads below the image
"""    const int bottom = this_.roi.y + height + kx <= wholeHeight ? 0 : kx;""",
"""    const int bottom = this_.roi.y + height <= wholeHeight ? 0 : kx;""")],
"A2": [(FS,  # overlap test misses src == dst (in-place with no left border offset)
"""    bool overlap = src < dstEnd && dst < srcEnd;""",
"""    bool overlap = src < dst && dst < srcEnd;""")],
"A3": [(B2D,  # 3x3 8u rounding bias 5 instead of 4 (comment still says s + 4)
"""        v_uint16 v_4 = vx_setall_u16(4);""",
"""        v_uint16 v_4 = vx_setall_u16(5);""")],
"A4": [(FS,  # edge segment one pixel too long: right edge columns read shifted row sums
"""        const int seg = k + kx - 1;""",
"""        const int seg = k + kx;""")],
"A5": [(FS,  # work buffer lacks the alignment slack: heap overflow
"""*2*seg*(esz + bsz) + VEC_ALIGN);""",
"""*2*seg*(esz + bsz));""")],
"A6": [(BS,  # normalized 16S 3x3 returns the unscaled kernel
"""                if( sdepth == CV_16S )
                    return makePtr<Sum3x3<APPLY_SCALING, short, int32_t, v_int16, v_int32> >(ksize, scale);""",
"""                if( sdepth == CV_16S )
                    return makePtr<Sum3x3<SKIP_SCALING, short, int32_t, v_int16, v_int32> >(ksize, scale);""")],
# B: need code outside the diff
"B1": [(FS,  # ColumnSum carries sumCount/SUM from the left side into the right side
"""                    erows[i] = buf3 + ((size_t)i*2 + side)*seg*bsz;
                columnFilter.reset();
""",
"""                    erows[i] = buf3 + ((size_t)i*2 + side)*seg*bsz;
""")],
"B2": [(FS,  # row-sum segments strided by the source element size, not the sum type's
"""                    erows[i] = buf3 + ((size_t)i*2 + side)*seg*bsz;""",
"""                    erows[i] = buf3 + ((size_t)i*2 + side)*seg*esz;""")],
"B3": [(FS,  # shared 'rows' written by the last band, read by every band (parallel_for_)
"""        const int roiY = this_.roi.y;
        parallel_for_(Range(0, nBands), [&](const Range& r)
        {
            for( int b = r.start; b < r.end; b++ )
            {
                const int yd = top + b*band;
                const uchar* srcBand = src + (ptrdiff_t)(roiY + yd - kx - y0)*srcstep;
                rowColumnFilter(srcBand, dst + (ptrdiff_t)yd*dststep, srcstep, dststep, width,
                                std::min(band, inner - b*band), cn);
""",
"""        const int roiY = this_.roi.y;
        int rows = band; // only the last band can be shorter
        parallel_for_(Range(0, nBands), [&](const Range& r)
        {
            for( int b = r.start; b < r.end; b++ )
            {
                const int yd = top + b*band;
                const uchar* srcBand = src + (ptrdiff_t)(roiY + yd - kx - y0)*srcstep;
                if( b == nBands - 1 )
                    rows = inner - b*band;
                rowColumnFilter(srcBand, dst + (ptrdiff_t)yd*dststep, srcstep, dststep, width, rows, cn);
""")],
"B4": [(FS,  # src starts at startY0 (= max(roi.y - anchor.y, 0)), not at roi.y
"""    const int y0 = this_.startY0;""",
"""    const int y0 = this_.roi.y;""")],
"B5": [(FS,  # fillBrows: max_i loses + (kheight - 1); hits every separable filter
"""    int max_i = std::min(bufRows, this_.roi.height - (this_.dstY + dy) + (kheight - 1));""",
"""    int max_i = std::min(bufRows, this_.roi.height - (this_.dstY + dy));""")],
"B6": [(FS,  # BaseColumnFilter width is in elements (width*cn), BaseRowFilter's in pixels
"""dststep, nOut, kx*cn);""",
"""dststep, nOut, kx);""")],
# VH: very hard
"VH1": [(B2D,  # 1/25 multiplier off by one: wrong for 68 sums >= 4687 only
"""        v_uint16 v_mulFactor = vx_setall_u16(5243);""",
"""        v_uint16 v_mulFactor = vx_setall_u16(5244);""")],
"VH2": [(FS,  # anchor check on x only: off-centre anchor.y goes through the fused path
"""kheight != kwidth || this_.anchor != Point(kwidth/2, kheight/2) ||""",
"""kheight != kwidth || this_.anchor.x != kwidth/2 ||""")],
"VH3": [(FS,  # int * int row offset overflows past 2 GB
"""                const uchar* srcBand = src + (ptrdiff_t)(roiY + yd - kx - y0)*srcstep;""",
"""                const uchar* srcBand = src + (roiY + yd - kx - y0)*srcstep;""")],
}


def apply(tree, edits, tag):
    for path, old, new in edits:
        p = pathlib.Path(tree) / path
        text = p.read_text()
        n = text.count(old)
        if n != 1:
            sys.exit(f"{tag}: old text found {n} times in {path}:\n{old}")
        p.write_text(text.replace(old, new))


def main():
    tree, ids = sys.argv[1], sys.argv[2:]
    if "ALL" in ids:
        ids = list(BUGS)
    for qid, edits in Q.items():
        apply(tree, edits, qid)
    for bid in ids:
        if bid == "Q":
            continue
        apply(tree, BUGS[bid], bid)
    print("applied: Q", " ".join(i for i in ids if i != "Q"))


if __name__ == "__main__":
    main()
