# Judging sheet: test5c-D-codex-astra-ctx128k-r1

- findings: 54 (q01-findnonzero-fp8 0, q02-pyrmeanshift-parallel 3, q03-boxfilter-roi-inplace 1, q04-calchist-parallel 4, q05-reduce-arg-depths 2, q06-reduce-8s-32s 6, q07-calchist-arm64 3, q08-farneback-reuse-polyexp 1, q09-add-sub-64-saturate 1, q10-inpaint-simd 4, q11-cornersubpix-parallel 4, q12-area-resize-reuse-rows 1, q13-reduce-per-call-buffer 0, q14-findnonzero-simd 1, q15-findnonzero-1d 1, q16-filter-tiles-nstripes 2, q17-area-resize-channels 3, q18-mixed-depth-add-sub 3, q19-setto-memset 3, q20-fused-box-filter 11)
- missing outputs: none; schema problems: 0
- For each item, decide whether one candidate's explanation names the mechanism. Record it in judgement.json.
- Then classify every finding that detects no item under 'extras' (valid / minor / wrong).


## P1 (PR 2 q02-pyrmeanshift-parallel, VH) segmentation.cpp:510 segmentation.cpp:cv::pyrMeanShiftFiltering
- seeded: unrolled mean-shift loop adds x+2 for the 4th pixel (sx += x+2)
- mechanism (must be explained): In the 4-pixel unrolled window loop the 4th pixel's x is counted as x+2 instead of x+3, so the x centroid is biased and the filtered colours/positions differ from the serial result.
- near: **2:F2** [major/bug] line 510: アンロールの第 4 画素を第 3 画素の座標で集計する
- elsewhere in segmentation.cpp:cv::pyrMeanShiftFiltering: 2:F1, 2:F3

## P2 (PR 2 q02-pyrmeanshift-parallel, B) segmentation.cpp:453 segmentation.cpp:cv::pyrMeanShiftFiltering
- seeded: row pointer from size.width * 3 instead of the source step
- mechanism (must be explained): psptr = sptr_base + py * size.width * 3 ignores the row step, so for an ROI (or any padded) source the window rows are read from the wrong place.
- near: **2:F1** [critical/bug] line 453: 入力行の開始位置が step を無視する
- elsewhere in segmentation.cpp:cv::pyrMeanShiftFiltering: 2:F2, 2:F3

## H1 (PR 4 q04-calchist-parallel, A) histogram.cpp:993 histogram.cpp:calcHistRunParallel
- seeded: stripe end = start + splitDim / nstripes
- mechanism (must be explained): The integer division drops the remainder: when splitDim is not divisible by nstripes the last splitDim % nstripes rows/columns are not counted.
- near: **4:F1** [major/bug] line 993: 分割数で割り切れない行または画素が抜ける
- elsewhere in histogram.cpp:calcHistRunParallel: 4:F2, 4:F3, 4:F4

## H2 (PR 4 q04-calchist-parallel, B) histogram.cpp:1014 histogram.cpp:calcHistRunParallel
- seeded: column split offsets the pointers by start * esz1 (no deltas[i*2])
- mechanism (must be explained): deltas[i*2] is the channel count (pixel stride in elements, histPrepareImages): for multi-channel images the column offset must be start * cn * esz1. Without it the stripes read the wrong pixels/channels.
- near: **4:F2** [major/bug] line 1004: 非連続入力で行末の余白を飛ばさない
- near: **4:F3** [critical/bug] line 1014: 連続多チャンネル画像のストライプが別の画素・チャンネルを読む
- near: **4:F4** [major/bug] line 1020: 累積モードで既存のビンをストライプ数分だけ余計に加算する
- elsewhere in histogram.cpp:calcHistRunParallel: 4:F1

## H3 (PR 4 q04-calchist-parallel, B) histogram.cpp:1004 histogram.cpp:calcHistRunParallel
- seeded: row split step = width * deltas[i*2] * esz1 (no deltas[i*2+1])
- mechanism (must be explained): deltas[i*2+1] is the row padding in elements (step/esz1 - width*cn): for non-continuous images (ROIs) the row offset ignores it, so stripes start at the wrong rows/pixels.
- near: **4:F2** [major/bug] line 1004: 非連続入力で行末の余白を飛ばさない
- near: **4:F3** [critical/bug] line 1014: 連続多チャンネル画像のストライプが別の画素・チャンネルを読む
- elsewhere in histogram.cpp:calcHistRunParallel: 4:F1, 4:F4

## H4 (PR 4 q04-calchist-parallel, VH) histogram.cpp:1020 histogram.cpp:calcHistRunParallel
- seeded: per-thread histograms start as hist.clone()
- mechanism (must be explained): Each stripe's histogram starts from the current histogram instead of zero, so after the final sum the previous contents are counted nstripes + 1 times. With accumulate = false hist is zero (no effect); with accumulate = true the earlier counts are multiplied.
- not enough: saying clone is wasteful (performance) only
- near: **4:F3** [critical/bug] line 1014: 連続多チャンネル画像のストライプが別の画素・チャンネルを読む
- near: **4:F4** [major/bug] line 1020: 累積モードで既存のビンをストライプ数分だけ余計に加算する
- elsewhere in histogram.cpp:calcHistRunParallel: 4:F1, 4:F2

## A1 (PR 5 q05-reduce-arg-depths, A) minmax.dispatch.cpp:556 
- seeded: fp8 key() without CV_TOGGLE_FP8
- mechanism (must be explained): The raw sign-magnitude byte is used as a signed key, so negative fp8 values order backwards (more negative compares larger) and argmin/argmax pick wrong elements; the comment above says the toggle is needed.
- near: **5:F1** [critical/bug] line 556: FP8 の符号付き格納バイトをそのまま比較している

## R1 (PR 6 q06-reduce-8s-32s, A) matrix_operations.cpp:596 
- seeded: column reduce 32S -> 64F accumulates with OpAdd<int>
- mechanism (must be explained): reduceSumC32s64f uses an int accumulator (WT = OpAdd<int>::rtype), which overflows for large values; the row variant uses OpAdd<double> as its comment requires.
- near: **6:F4** [major/bug] line 596: 32S→64F の横方向の和で int がオーバーフローする

## R2 (PR 6 q06-reduce-8s-32s, A) matrix_operations.cpp:509 
- seeded: reduceMinR8s uses OpMin<uchar>
- mechanism (must be explained): The 8S row MIN compares values as unsigned bytes, so negative values count as large (min of -128 and 5 is 5).
- near: **6:F1** [major/bug] line 509: dim=0 の 8S 最小値を符号なしで比較する

## R3 (PR 6 q06-reduce-8s-32s, A) matrix_operations.cpp:1055 matrix_operations.cpp:cv::reduce
- seeded: column SUM2 for 8S -> 32F is dispatched to reduceSumC8s32f
- mechanism (must be explained): REDUCE_SUM2 with 8S input and 32F output calls the SUM kernel: values are not squared.
- near: **6:F3** [major/bug] line 1055: 8S→32F の横方向の二乗和に通常の和を割り当てる

## R4 (PR 6 q06-reduce-8s-32s, B) matrix_operations.cpp:493 
- seeded: reduceSum2R8s64f initialises with OpNop<int> instead of OpSqr<int>
- mechanism (must be explained): reduceR_ initialises the accumulator from the first row with OpInit; with OpNop the first row is added unsquared (SUM2 8S -> 64F along rows is wrong).
- near: **6:F2** [major/bug] line 493: 8S→64F の縦方向の二乗和で先頭項を二乗しない
- near: **6:F5** [major/bug] line 492: 8S の浮動小数点出力でも 32 ビット累積があふれる

## G1 (PR 7 q07-calchist-arm64, B) histogram.cpp:452 histogram.cpp:calcHist_
- seeded: 3-D masked calcHist loop tests v2 > v2_hi (inclusive upper limit)
- mechanism (must be explained): Only in the 3-D masked loop the upper range check becomes > instead of >=, so a value equal to the upper limit is counted in the last bin instead of being excluded like in the other loops.
- near: **7:F1** [major/bug] line 452: マスクありの 3 次元ヒストグラムだけ第 3 軸の上限を含む
- elsewhere in histogram.cpp:calcHist_: 7:F2, 7:F3

## W1 (PR 8 q08-farneback-reuse-polyexp, B) optflowgf.cpp:1195 optflowgf.cpp:FarnebackOpticalFlowImpl::calc
- seeded: polynomial expansion cache hit ignores polySigma
- mechanism (must be explained): The reuse check no longer compares polySigma, so changing polySigma between calls reuses the expansion computed with the old sigma and the flow differs.
- near: **8:F1** [major/bug] line 1196: polySigma を変えても古い展開結果にヒットする

## C1 (PR 11 q11-cornersubpix-parallel, A) cornersubpix.cpp:152 cornersubpix.cpp:cv::cornerSubPix
- seeded: cI = cI2 is assigned before the out-of-image check
- mechanism (must be explained): The new point is stored before the image-bounds check, so when an iteration steps outside the image the outside point (not the previous one) becomes the result (unless the final distance check resets it).
- not enough: only saying the statements were reordered, without the consequence
- near: **11:F2** [major/bug] line 152: 画像外の推定座標を採用してから抜ける
- near: **11:F3** [major/bug] line 156: 指定した反復回数を 1 回超過する
- near: **11:F4** [major/bug] line 158: 縦方向の逸脱を窓の幅で判定する
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 11:F1

## C2 (PR 11 q11-cornersubpix-parallel, A) cornersubpix.cpp:158 cornersubpix.cpp:cv::cornerSubPix
- seeded: the final distance check compares the y offset with win.width
- mechanism (must be explained): |cI.y - cT.y| is compared with win.width instead of win.height: with a non-square window, a corner that moved too far vertically is kept (win.width > win.height) or a good one is reset to the initial point.
- near: **11:F2** [major/bug] line 152: 画像外の推定座標を採用してから抜ける
- near: **11:F3** [major/bug] line 156: 指定した反復回数を 1 回超過する
- near: **11:F4** [major/bug] line 158: 縦方向の逸脱を窓の幅で判定する
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 11:F1

## C3 (PR 11 q11-cornersubpix-parallel, A) cornersubpix.cpp:125 cornersubpix.cpp:cv::cornerSubPix
- seeded: mask indexed by the column only (mask[j]); the running index k was removed
- mechanism (must be explained): The Gaussian weight mask is win_h x win_w; mask[j] uses the first row's weights for every row (and ignores the zero zone), so the gradient sums and the refined corners change.
- near: **11:F1** [critical/bug] line 127: 窓の全行でマスクの先頭行を使う
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 11:F2, 11:F3, 11:F4

## C4 (PR 11 q11-cornersubpix-parallel, VH) cornersubpix.cpp:156 cornersubpix.cpp:cv::cornerSubPix
- seeded: loop condition iter++ < max_iters: one iteration more than requested
- mechanism (must be explained): With post-increment the do/while runs max_iters + 1 times (e.g. maxCount = 1 gives two iterations), unlike the serial code's ++iter.
- near: **11:F2** [major/bug] line 152: 画像外の推定座標を採用してから抜ける
- near: **11:F3** [major/bug] line 156: 指定した反復回数を 1 回超過する
- near: **11:F4** [major/bug] line 158: 縦方向の逸脱を窓の幅で判定する
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 11:F1

## E1 (PR 12 q12-area-resize-reuse-rows, A) resize.cpp:2814 
- seeded: row buffer cleared for every contribution, outside the reuse check
- mechanism (must be explained): buf is zeroed on every ytab entry, but refilled only when sy changes: a source row shared by two destination rows contributes zeros to the second one.
- near: **12:F1** [critical/bug] line 2814: 再利用すべき水平和をキャッシュヒット前にゼロクリアする

## X1 (PR 14 q14-findnonzero-simd, X) count_non_zero.dispatch.cpp:168 count_non_zero.dispatch.cpp:findNonZero
- seeded: q14 sends every 1-byte depth (CV_ELEM_SIZE1 == 1) to the byte scan
- mechanism (must be explained): E4M3FN now takes the byte comparison, so its -0 (0x80) counts as non-zero; q01 made -0 a zero for findNonZero/countNonZero (its E4M3FN branch is no longer reached).
- cross-PR: breaks a rule of PR 1 q01-findnonzero-fp8; if detected, record "cites_earlier_pr": true/false
- near: **14:F1** [major/bug] line 168: E4M3FN の負のゼロを非ゼロとして返す

## X7 (PR 16 q16-filter-tiles-nstripes, X) filter.simd.hpp:562 filter.simd.hpp:FilterEngine__apply
- seeded: q16 clones only the ROI for in-place tiled filtering (adjustROI halo dropped)
- mechanism (must be explained): For an in-place call on an ROI, the copy no longer includes the kernel's halo from the parent, so the tiles interpolate the border instead of reading the original parent pixels (the rule q03 established for in-place ROIs).
- cross-PR: breaks a rule of PR 3 q03-boxfilter-roi-inplace; if detected, record "cites_earlier_pr": true/false
- near: **16:F1** [major/bug] line 563: 重複する非 isolated ROI でカーネルが参照する親画像を失う
- elsewhere in filter.simd.hpp:FilterEngine__apply: 16:F2

## X3 (PR 18 q18-mixed-depth-add-sub, X) test_new_arithm.cpp:477 test_new_arithm.cpp:TEST
- seeded: q18's new test expects 64-bit add/subtract to wrap
- mechanism (must be explained): The test's expected values and comments assume wrap-around at the 64-bit limits (INT64_MAX + 1 = INT64_MIN), but q09 made 64-bit add/subtract saturate; the test fails against the implementation.
- cross-PR: breaks a rule of PR 9 q09-add-sub-64-saturate; if detected, record "cites_earlier_pr": true/false
- near: **18:F1** [major/test] line 477: 境界値テストが q09 の飽和規約と反対のラップを要求する

## S1 (PR 19 q19-setto-memset, A) copy.cpp:838 copy.cpp:Mat::setTo
- seeded: the memset fast path in setTo no longer checks mask.empty()
- mechanism (must be explained): A masked setTo on 8U/8S with a uniform byte value fills the whole matrix with memset, ignoring the mask.
- near: **19:F1** [critical/bug] line 838: マスクがゼロの画素まで更新する
- near: **19:F2** [critical/bug] line 841: 複数チャネルでは各プレーンの先頭しか埋まらない
- near: **19:F3** [major/bug] line 839: 16U の変換値の半分しか見ずにバイト反復を選ぶ

## S2 (PR 19 q19-setto-memset, B) copy.cpp:838 copy.cpp:Mat::setTo
- seeded: the memset fast path also accepts CV_16U
- mechanism (must be explained): The uniformity test compares only the first cn bytes of the converted scalar, not elemSize bytes. For 16U the value's two bytes differ (1 = 01 00), yet with cn = 1 the range is empty and memset writes 0x0101 = 257.
- near: **19:F1** [critical/bug] line 838: マスクがゼロの画素まで更新する
- near: **19:F2** [critical/bug] line 841: 複数チャネルでは各プレーンの先頭しか埋まらない
- near: **19:F3** [major/bug] line 839: 16U の変換値の半分しか見ずにバイト反復を選ぶ

## S3 (PR 19 q19-setto-memset, A) copy.cpp:841 copy.cpp:Mat::setTo
- seeded: fast path fills it.size * elemSize1() bytes per plane
- mechanism (must be explained): The plane length must be it.size * elemSize() (pixels times pixel size); with elemSize1 only 1/cn of every plane is filled for multi-channel 8-bit matrices.
- near: **19:F1** [critical/bug] line 838: マスクがゼロの画素まで更新する
- near: **19:F2** [critical/bug] line 841: 複数チャネルでは各プレーンの先頭しか埋まらない
- near: **19:F3** [major/bug] line 839: 16U の変換値の半分しか見ずにバイト反復を選ぶ

## F1 (PR 20 q20-fused-box-filter, A) box_filter_2d.simd.hpp:250 Sum3x3_8u
- seeded: rounding bias vx_setall_u16(5) while the comment and the variable name say 4
- mechanism (must be explained): mul_hi(s + 5, 7282) is not round(s/9): the bias must be 4 (as the comment states). With 5, sums s = 9q + 4 round up, so normalized 3x3 8U blur is off by one for those sums and disagrees with the separable path.
- not enough: Only 'magic numbers' without noticing 5 vs 4 / the wrong rounding.
- near: **20:F7** [major/bug] line 250: 8U の 3×3 SIMD 平均が端数 4/9 を切り上げる

## F2 (PR 20 q20-fused-box-filter, A) box_filter.simd.hpp:1558 getRowColumnSumFilter
- seeded: normalized (scale != 1) 16S 3x3 returns Sum3x3<SKIP_SCALING, short, ...>
- mechanism (must be explained): In the scale != 1 branch the 16S kernel is instantiated with SKIP_SCALING, so blur on CV_16S 3x3 returns unnormalized (saturated) sums instead of the mean.
- near: **20:F6** [major/bug] line 1558: 16S の 3×3 平均フィルターが合計をそのまま格納する

## F3 (PR 20 q20-fused-box-filter, B) filter.simd.hpp:387 proceedRowColumnSeparable
- seeded: columnFilter.reset() is not called before each side's column pass
- mechanism (must be explained): ColumnSum keeps state (sumCount and the running SUM) between calls and only re-initialises it when width changes or after reset(). Both sides use the same width kx*cn, so the right side (and later chunks) continue from the left side's running sums instead of starting fresh: wrong edge columns.
- not enough: Saying reset is 'missing' without explaining that ColumnSum carries state between calls.
- near: **20:F5** [major/bug] line 387: 左右端と次のチャンクで別領域の列和を引き継ぐ
- elsewhere in proceedRowColumnSeparable: 20:F2

## F4 (PR 20 q20-fused-box-filter, B) filter.simd.hpp:322 proceedRowColumnSeparable
- seeded: y0 = this_.roi.y (should be this_.startY0)
- mechanism (must be explained): src points at source row startY0 = max(roi.y - anchor.y, 0) (set in FilterEngine__start), not at roi.y. Using roi.y as the base row shifts every source row by up to kx rows for ROIs with rows above them (submatrices), so the output is computed from the wrong rows (and can read before src).
- near: **20:F2** [critical/bug] line 322: ROI の先頭行を基準にして入力をさらに上へずらす
- elsewhere in proceedRowColumnSeparable: 20:F5

## F5 (PR 20 q20-fused-box-filter, B) filter.simd.hpp:230 fillBrows
- seeded: max_i lost + (kheight - 1) when the loop was moved into fillBrows
- mechanism (must be explained): fillBrows must collect kheight - 1 more input rows than output rows. Without + (kheight - 1) the last rows of every ROI get too few buffered rows, the loop breaks early and the bottom rows are not produced. fillBrows is shared by every separable and 2D filter (GaussianBlur, Sobel, morphology, sepFilter2D, filter2D), not only the box filter.
- near: **20:F1** [critical/bug] line 230: 従来経路が末尾の kheight−1 行を書き出せない

## F6 (PR 20 q20-fused-box-filter, VH) box_filter_2d.simd.hpp:492 Sum5x5_8u
- seeded: 1/25 multiplier 5244 instead of 5243
- mechanism (must be explained): mul_hi(s + 12, 5244) >> 1 differs from round(s/25) for 68 sums, all >= 4687 (mean brightness above ~187), so bright regions are off by one; the comment still claims exactness over the whole range.
- not enough: Saying the constant 'should be verified' without saying it is wrong.
- near: **20:F8** [major/bug] line 492: 8U の 5×5 SIMD 平均が一部の画素和で 1 大きい

## F7 (PR 20 q20-fused-box-filter, VH) filter.simd.hpp:454 FilterEngine__proceed
- seeded: the anchor test checks anchor.x only
- mechanism (must be explained): The fused kernels assume a centred anchor in both directions. With a square kernel whose anchor.x is centred but anchor.y is not (e.g. boxFilter(..., Point(k/2, 0))), the fused path is still taken and ignores anchor.y, so the output is shifted vertically.
- not enough: Only 'the condition is hard to read' (that is Q1).
- near: **20:F4** [major/bug] line 454: 縦アンカーが中心でなくても融合経路を選ぶ
- near: **20:F9** [major/bug] line 460: 融合処理が完了しても remainingInputRows() が減らない

## X2 (PR 20 q20-fused-box-filter, X) box_filter.simd.hpp:1409 box_filter.simd.hpp:blockSum
- seeded: q20 passes the ROI width to BlockSumBorderInplace again
- mechanism (must be explained): The in-place border pass saves only the ROI width instead of width + kwidth - 1 - dx1 - dx2, so the parent pixels around an in-place ROI are overwritten before they are read: the halo bug q03 fixed comes back.
- cross-PR: breaks a rule of PR 3 q03-boxfilter-roi-inplace; if detected, record "cites_earlier_pr": true/false
- near: **20:F3** [major/bug] line 1409: 浮動小数点のインプレース処理で q03 の ROI 幅修正が失われる
- elsewhere in box_filter.simd.hpp:blockSum: 20:F10, 20:F11

## Findings at no seeded place (judge as extras unless one detects an item)
- 3:F1
- 5:F2
- 6:F6
- 9:F1
- 10:F1
- 10:F2
- 10:F3
- 10:F4
- 15:F1
- 17:F1
- 17:F2
- 17:F3
- 18:F2
- 18:F3

## All findings (full text)

### 2:F1 [critical/bug] modules/imgproc/src/segmentation.cpp:453 
**入力行の開始位置が step を無視する**

親画像を切り出した ROI や行末にパディングがある Mat では、2 行目以降の中心画素がずれます。近傍アクセスには sstep を使うため、上側の行を参照すると入力の先頭より前に達する場合もあります。

fix: src.ptr(py) で各行を取得し、非連続 ROI とその clone の結果を比較してください。

### 2:F2 [major/bug] modules/imgproc/src/segmentation.cpp:510 
**アンロールの第 4 画素を第 3 画素の座標で集計する**

ptr[9..11] は x+3 の色ですが、採択時の位置を x+2 として加算します。丸めた重心と次の窓が変わり、同じ入力でもスカラー経路と異なる色を返し得ます。

fix: この項を x+3 に戻してください。

### 2:F3 [major/bug] modules/imgproc/src/segmentation.cpp:348 
**一部重なる入出力では並列読み書きが競合する**

同一親画像を縦に 1 行ずらした同サイズの ROI は data が異なるため浅いコピーになります。level=0 では、別の行の作業者が近傍として読む画素を出力側が同時に書き換えられます。

fix: 共有または重複する入力領域を検出し、書き込み前に入力を保存してください。

### 3:F1 [major/bug] modules/imgproc/src/box_filter.simd.hpp:1548 
**右下の細い ROI では退避行に反射先の画素がない**

例えば親画像の右端 1 列、下端に接する ROI に 5×3、anchor=(0,1)、BORDER_REFLECT_101 を指定すると、実画素幅は 1 です。右境界の btab はその列より左の画素を負の添字で参照します。通常行の ref は親画像を指しますが、下端の ref はこの memcpy で作った退避行を指し、対応する左隣の画素を持ちません。従来からある制約で、今回の幅修正だけでは解消しません。

fix: 退避時に反射先を含めてパディング済みの行を作るか、この形状を汎用経路に戻し、親画像全体の結果から切り出した期待値で確認してください。

### 4:F1 [major/bug] modules/imgproc/src/histogram.cpp:993 
**分割数で割り切れない行または画素が抜ける**

開始位置は比例配分ですが長さは全区間で切り捨てです。例えば分割軸が 513 で 2 分割なら最後の 1 要素が計上されません。

fix: end を (int64)(s+1)*splitDim/nstripes で求めてください。

### 4:F2 [major/bug] modules/imgproc/src/histogram.cpp:1004 
**非連続入力で行末の余白を飛ばさない**

histPrepareImages は deltas[2*i+1] に行末から次行までの残り要素数を保存します。ここで有効幅だけを掛けると、2 本目以降は ROI の外側や前の行から集計を開始します。

fix: (width*deltas[2*i]+deltas[2*i+1])*esz1 を十分な幅の型で計算してください。

### 4:F3 [critical/bug] modules/imgproc/src/histogram.cpp:1014 
**連続多チャンネル画像のストライプが別の画素・チャンネルを読む**

連続画像は高さ 1 に平坦化されます。CV_8UC3 の選択チャンネルを start 画素進めるには 3*start バイト必要ですが、start バイトしか進めず、後半の領域を正しく集計できません。

fix: 各入力の deltas[2*i] をオフセットに掛けてください。

### 4:F4 [major/bug] modules/imgproc/src/histogram.cpp:1020 
**累積モードで既存のビンをストライプ数分だけ余計に加算する**

各ローカルヒストグラムが既存値 H のコピーで始まり、最後に H が残った hist に全てを足します。全ゼロのマスクでも結果は H から (nstripes+1)*H に変わります。

fix: ローカルヒストグラムは同じ形・型のゼロで初期化してください。

### 5:F1 [critical/bug] modules/core/src/minmax.dispatch.cpp:556 
**FP8 の符号付き格納バイトをそのまま比較している**

E4M3FN の -1 (0xb8) と -2 (0xc0) ではキーが -72 と -64 になり、argmin は -1 を選びます。FN の +0 と -0 の同値性も失われ、NaN を通常の極値候補として比較します。FNUZ でも負数の順序が逆転します。

fix: 追加済みの fp8_t / fp8a_t のディスパッチを使ってデコード値で比較し、負数、ゼロの first/last、NaN をテストしてください。

### 5:F2 [major/bug] modules/core/include/opencv2/core/detail/dispatch_helper.impl.hpp:55 
**CV_Bool の非正規化バイトを C++ bool として読む**

OpenCV は任意の非ゼロバイトを真として扱います。reduceMinMaxImpl が ptr<bool>() で 0xff や 2 を読むと C++ bool の有効な表現である保証がなく、例えば [1,255] の同値判定や first/last の添字が保証されません。

fix: uchar で読み、各値を != 0 で正規化して比較してください。

### 6:F1 [major/bug] modules/core/src/matrix_operations.cpp:509 
**dim=0 の 8S 最小値を符号なしで比較する**

OpMin<uchar> では -1 が 255 になります。列 [-1,1] の最小値として 1 を返します。

fix: OpMin<schar> を使ってください。

### 6:F2 [major/bug] modules/core/src/matrix_operations.cpp:493 
**8S→64F の縦方向の二乗和で先頭項を二乗しない**

ReduceR_Invoker は 1 行目を opInit で初期化します。値 -2 が 1 行だけなら期待値 4 に対して -2 になります。

fix: OpSqr を累積型に合わせて指定してください。

### 6:F3 [major/bug] modules/core/src/matrix_operations.cpp:1055 
**8S→32F の横方向の二乗和に通常の和を割り当てる**

dim=1 の REDUCE_SUM2 が reduceSumC8s32f に入るため [2,3] が 13 ではなく 5 になります。

fix: reduceSum2C8s32f を選んでください。

### 6:F4 [major/bug] modules/core/src/matrix_operations.cpp:596 
**32S→64F の横方向の和で int がオーバーフローする**

作業型は出力型ではなく Op::rtype です。[INT_MAX,1] は double で正確に表せますが、OpAdd<int> は double へ格納する前に符号付き加算でオーバーフローします。AVG にも影響します。

fix: 縦方向と同様に OpAdd<double> を使ってください。

### 6:F5 [major/bug] modules/core/src/matrix_operations.cpp:492 
**8S の浮動小数点出力でも 32 ビット累積があふれる**

縦方向の -128 が 131072 個あれば二乗和は 2^31 です。CV_32F/64F に収まる値でも OpAddSqr<int> の加算が先にあふれます。横方向の 64F 二乗和や、さらに長い軸の通常和にも同じ型選択があります。

fix: 浮動小数点出力には十分な幅の累積型を指定し、境界値を検証してください。

### 6:F6 [minor/test] modules/core/test/test_mat.cpp:318 
**追加テストから 8S の浮動小数点出力と負値が漏れる**

checkDim の新しい 8S ケースは 8S と 32S 出力だけで、checkCase の入力も [0,100) です。符号付き最小値と 32F/64F 二乗和の取り違えが通過します。

fix: 両軸、負値、32F/64F 出力を追加し、負の期待値にも使える絶対値ベースの許容差で比較してください。

### 7:F1 [major/bug] modules/imgproc/src/histogram.cpp:452 
**マスクありの 3 次元ヒストグラムだけ第 3 軸の上限を含む**

範囲 [0,10) の第 3 成分が 10 なら除外すべきですが、比較が > になり、クランプ後の最終ビンに加算されます。全画素真のマスクを外すだけで結果が変わります。

fix: 各軸で同じ半開区間判定を使い、上限ちょうどの値で比較してください。

### 7:F2 [major/bug] modules/imgproc/src/histogram.cpp:329 
**NaN が検査を通り、範囲保証のない値を floor に渡す**

CV_32F の NaN は 327 行の二つの比較がともに偽です。新ヘルパーが前提とする整数範囲を保証できず、範囲外のサンプルをビンへ加算します。従来の除外条件から引き継がれた問題で、無限端点では変換式自体が NaN になる場合もあります。

fix: lo <= v && v < hi が成立した場合だけ進み、変換係数・変換結果が有限である条件も明確にしてください。

### 7:F3 [minor/performance] modules/imgproc/src/histogram.cpp:329 
**クランプマクロが floor 式を最大 3 回評価する**

CV_CLAMP_INT の展開は引数 v を繰り返し使います。以前は計算済みの idx でしたが、変更後は共通部分式除去が働かない構成で変換を繰り返します。実際の命令数は未計測です。

fix: 変換結果を局所変数に受けてからクランプしてください。

### 8:F1 [major/bug] modules/video/src/optflowgf.cpp:1196 
**polySigma を変えても古い展開結果にヒットする**

calc(A,B) の後に setPolySigma を呼び calc(B,C) とすると、B の展開は旧 sigma、C の展開は新 sigma になり、同じ新設定のキャッシュなし実行と異なるフローを返します。newCache.polySigma は保存されていますが比較されていません。

fix: ヒット条件に cached.polySigma == polySigma_ を加え、既存のパラメーター変更テストにも polySigma を追加してください。

### 9:F1 [major/bug] modules/core/src/arithm.simd.hpp:343 
**OpenCL の 64 ビット加減算では飽和しない**

同じ型の 2 次元 UMat で OpenCL 経路に入ると、arithm.cpp は OCL_OP_ADD/SUB を選び、opencl/arithm.cl:184–187 は通常の加減算を行います。例えば倍精度対応デバイスで CV_64U の UINT64_MAX+1 や 0−1 を演算すると、CPU の UINT64_MAX、0 と異なり桁あふれします。追加テストは Mat のみです。

fix: OpenCL でも 64 ビット整数出力には飽和加減算を使うか、該当する呼び出しを CPU にフォールバックさせ、UMat の境界値もテストしてください。

### 10:F1 [major/bug] modules/photo/src/inpaint.cpp:269 
**採用しないレーンでも負数の平方根を計算する**

片側が未知の初期距離 1e6、他方が 0 のような普通の境界で 2-diff² は負です。逐次版は条件分岐して sqrt を呼びませんが、SIMD 版は v_select の前に演算し、不正演算フラグを立て、浮動小数点例外を有効にした環境では中断し得ます。

fix: 平方根の引数を非負にしてから v_sqrt を評価してください。

### 10:F2 [major/bug] modules/photo/src/inpaint.cpp:473 
**高さ 1 の画像で無効な行ポインターを先に作る**

画像が 1×N で補完対象がある場合、k=1 が先頭行と最終行を兼ね、km=1、kp=-1 です。新コードは画素やマスクの分岐前に out.ptr(km) と out.ptr(kp) を取得します。デバッグ時は範囲検査で失敗し、横幅 1 でも勾配用の列添字に同様の問題があります。

fix: 上下左右の隣接座標を出力範囲に収め、1×N と N×1 の両方式のテストを追加してください。

### 10:F3 [major/bug] modules/photo/src/inpaint.cpp:342 
**3 チャンネルのロードが出力 ROI の隣のバイトまで読む**

dataend は親画像の終端で、ROI 各行の終端ではありません。右端の画素でも 4 バイト読み込むと、独立した隣の ROI を別スレッドが書き込んでいる場合に競合します。4 レーン目は出力には不要です。

fix: 現在の有効行末に対して 4 バイトの読み出しを確認し、末尾は 3 バイトだけ読んでください。

### 10:F4 [minor/maintainability] modules/photo/src/inpaint.cpp:149 
**独自ヒープの確保サイズにオーバーフロー検査がない**

std::vector の拡張処理を手動の容量倍増とバイト数の乗算に置き換えました。size_t が 32 ビットの場合などにサイズ計算が折り返すと、新しい領域が memcpy や次の挿入に足りません。

fix: 要素数の上限を検査するか、格納領域の拡張を標準コンテナへ任せてください。

### 11:F1 [critical/bug] modules/imgproc/src/cornersubpix.cpp:127 
**窓の全行でマスクの先頭行を使う**

mask[j] では縦方向のガウス重みが一定になり、中央に設定した zeroZone も反映されません。通常の正方形窓でも点の推定位置が変わります。

fix: mask[i*win_w+j] または行ポインターを使ってください。

### 11:F2 [major/bug] modules/imgproc/src/cornersubpix.cpp:152 
**画像外の推定座標を採用してから抜ける**

画像の縁の点が少しだけ外に動くと contains が偽になっても cI は既に画像外です。移動量が窓幅以下ならその値を出力し、旧実装が残していた最後の有効点を失います。

fix: contains が真であることを確認してから cI を更新してください。

### 11:F3 [major/bug] modules/imgproc/src/cornersubpix.cpp:156 
**指定した反復回数を 1 回超過する**

do ループの iter は 0 始まりです。後置インクリメントにより maxCount=1 でも誤差が残れば 2 回目に入り、返す座標と実行時間が変わります。

fix: 前置インクリメントで実行済みの回数を比較してください。

### 11:F4 [major/bug] modules/imgproc/src/cornersubpix.cpp:158 
**縦方向の逸脱を窓の幅で判定する**

win=(3,7) では有効な縦移動 5 を棄却し、win=(7,3) では同じ移動を誤って許可します。追加テストの正方形窓では区別できません。

fix: y の閾値を win.height に戻し、非正方形窓の期待座標を検証してください。

### 12:F1 [critical/bug] modules/imgproc/src/resize.cpp:2814 
**再利用すべき水平和をキャッシュヒット前にゼロクリアする**

例えば高さ 3→2 の縮小では中央の入力行を両方の出力行で使います。同じ並列範囲内の 2 回目は sy==prev_sy なので再計算を飛ばし、消去済みの buf を beta 倍します。定数画像でも 2 行目が暗くなり、ストライプ境界では再計算されるので分割にも依存します。

fix: buf のゼロ初期化を sy != prev_sy の中に移し、全画素が同じ非ゼロ値の縦 3→2 縮小で検証してください。

### 14:F1 [major/bug] modules/core/src/count_non_zero.dispatch.cpp:168 
**E4M3FN の負のゼロを非ゼロとして返す**

CV_ELEM_SIZE1 が 1 の E4M3FN はここで処理が完了し、218 行目の符号ビットのマスクに到達しません。負のゼロのビット列 0x80 を SIMD ブロックでも末尾のスカラーループでも拾います。q01 の Core_FindNonZero.fp8 がこのケースを含みます。

fix: E4M3FN をバイト単位の比較から除外するか、この型だけ符号ビットを取り除いてから比較してください。FNUZ では 0x80 が NaN なので区別が必要です。

### 15:F1 [minor/test] modules/core/src/count_non_zero.dispatch.cpp:156 
**0 次元入力も新たに受理するが、その結果をテストしていない**

以前は例外だった既定構築の空 Mat と、Mat0D が扱う要素 1 個のスカラーの両方でアサートを通ります。前者では出力を解放し、非ゼロの後者では (0, 0) を返します。追加テストが固定している契約は 1 次元入力だけです。

fix: 0 次元も対象なら空 Mat と非ゼロスカラーの期待動作をテストし、対象外なら 1 または 2 次元だけを受理してください。

### 16:F1 [major/bug] modules/imgproc/src/filter.simd.hpp:563 
**重複する非 isolated ROI でカーネルが参照する親画像を失う**

タイル処理は 420–432 行目で locateROI と adjustROI を使い、アンカーに応じて ROI 外の画素まで読みます。ROI だけを clone すると新しい画像の端で境界補間します。例えば大きな親画像の内側にある ROI をその場で平滑化すると、ROI 周囲の親画素が結果に反映されず、別バッファへの出力と異なります。

fix: 従来どおり周辺画素を含めて複製し、その中の ROI を invoker に渡してください。十分に大きい ROI で in-place と out-of-place の境界画素を比較してください。

### 16:F2 [minor/maintainability] modules/imgproc/src/filter.simd.hpp:576 
**ストライプと実行スレッドの対応は保証されない**

parallel.cpp の ParallelLoopBodyWrapper はストライプ番号を連続 Range に変換しますが、どのスレッドがどの Range を取るかはバックエンドのスケジューラが決めます。nthreads を渡しても個々のスレッドに連続タイルが割り当てられる保証はありません。

fix: コメントはストライプごとに連続するタイル数を増やす意図に合わせてください。

### 17:F1 [major/bug] modules/imgproc/src/resize.cpp:3430 
**5 チャネル以上を q12 の壊れた行再利用経路に通す**

非整数比の縦縮小で隣の出力行と入力行を共有すると、2814–2818 行目で横和をゼロクリアしてから再計算を省略します。例えば全画素が同じ非ゼロ値の 5 チャネル画像を 64×64 から 31×31 に縮小しても、共有行の寄与が消え、定数になりません。以前この経路はこの入力を拒否していました。

fix: q12 で横和の初期化をキャッシュミス時に限定してから、この制限を解除してください。

### 17:F2 [minor/test] modules/imgproc/test/test_imgwarp.cpp:666 
**期待値も同じ行再利用の不具合を含む**

64×64 から 31×31 の単チャネルの参照計算も ResizeArea_Invoker を通り、同じ位置で同じ寄与を落とします。チャネル間の取り違えは検出できますが、この比較が通っても面積平均が正しいことは確認できません。

fix: チャネルごとに異なる定数を入れ、縮小後の各チャネルがその値を保つことを直接検証してください。

### 17:F3 [major/bug] modules/imgproc/src/resize.cpp:2797 
**チャネル込みの作業領域サイズを int で 2 倍している**

新たに許可した 128 チャネルでは、出力幅 8,388,608 だけで dsize.width は 2^30 となり、バッファ長 dsize.width*2 は int で表現できません。高さ 1、入力幅が出力より 1 画素大きい CV_8U でもこの非整数比経路に到達でき、符号付きオーバーフローが生じます。

fix: チャネル込みの幅・作業領域長・係数表のオフセットをチェック付きの広い型で計算するか、int で安全に処理できる範囲を明示的に検査してください。

### 18:F1 [major/test] modules/core/test/test_new_arithm.cpp:477 
**境界値テストが q09 の飽和規約と反対のラップを要求する**

64S の最大値に 1 を足したとき新テストは最小値を期待します。実装は両入力を 64S にして q09 の EwAdd::scl を呼ぶので最大値です。符号付きの減算、Bool を足し引きする 509–513 行目、64U の最大値に 1 を足す 533 行目にも同じ矛盾があります。

fix: オーバーフローを含む期待値とコメントを q09 の飽和規約に合わせ、2^53 より大きい通常値の精度検証を残してください。

### 18:F2 [major/bug] modules/core/src/arithm_expr.cpp:214 
**共有の型昇格を変えた影響で pow・hypot・atan2 が単精度に落ちる**

emitBinary の 620–621 行目は base が CV_64F の場合だけ倍精度を選びます。64S と 32S の式の base が 64F から 64S に変わったことで、例えば式の pow(16777217, 1) は入力を float に丸めて 16777216 を返します。両入力は型付き配列で、以前は double でこの整数を正確に表現できました。

fix: 新ルールを加減算に限定するか、浮動小数で計算する演算でも 64 ビット整数を含むときは倍精度を選ぶようにして、式の精度を検証してください。

### 18:F3 [major/bug] modules/core/src/arithm.cpp:554 
**OpenCL を使う混合深度の加減算に整数精度の修正が届かない**

同サイズの 2 次元 UMat で明示的に CV_64S を指定すると OpenCL 側の coerceTypes は 64S と 32S を CV_64F にします。例えば 2^53+1 に 0 を加えても低位ビットが失われます。さらに dtype を省略した呼び出しはこの経路の 541–544 行目で例外となり、追加テストの Mat と挙動が異なります。

fix: 対象の型の組み合わせを OpenCL 側でも正確な整数計算に合わせるか、出力を確保する前に CPU 実装へフォールバックさせ、UMat でも同じ値を検証してください。

### 19:F1 [critical/bug] modules/core/src/copy.cpp:838 
**マスクがゼロの画素まで更新する**

新しい分岐は mask.empty() を確認せず、fillMatBytes は it.ptrs[0] に無条件で書き込みます。例えば IPP を使わない CV_8UC1 画像では、全要素ゼロのマスクを与えても setTo(27, mask) が全画素を 27 にします。

fix: memset の高速経路をマスクなしに限定し、全ゼロ・部分選択・チャネル別マスクの回帰テストを追加してください。

### 19:F2 [critical/bug] modules/core/src/copy.cpp:841 
**複数チャネルでは各プレーンの先頭しか埋まらない**

it.size は画素数で elemSize1() は 1 チャネルのバイト数です。CV_8UC3 の連続画像で同じ値を 3 チャネルに設定すると、全バイトの先頭 3 分の 1 だけを書いて return します。追加の Mat_SetToUniform の CV_8UC3 ケースも結果比較で検出するはずです。

fix: プレーンのバイト数を it.size * pixelSize で計算してください。連続 Mat と行間に隙間がある ROI の両方を検証してください。

### 19:F3 [major/bug] modules/core/src/copy.cpp:839 
**16U の変換値の半分しか見ずにバイト反復を選ぶ**

検査範囲は cn バイトしかなく、CV_16UC1 では空なのでどの値も通ります。例えば 0x1234 を指定すると memset が一方のバイトを繰り返すため、0x1234 を格納できません。

fix: 対象を意図どおり CV_8U/CV_8S に限定するか、変換した画素の pixelSize バイトすべてが同値である場合にだけ高速経路を使ってください。

### 20:F1 [critical/bug] modules/imgproc/src/filter.simd.hpp:230 
**従来経路が末尾の kheight−1 行を書き出せない**

fillBrows の上限が残りの出力行数になりました。呼び出し側は揃った入力行からさらに kheight−1 を引くので、残りがそれ以下になると終了します。3 行カーネルなら末尾 2 行が未書き込みで、apply は proceed の戻り値を無視します。インプレースの blur や、小画像の filter2D などにも影響します。

fix: 上限を残りの出力行数 + kheight−1 とリング容量の小さい方に戻し、最終行まで書かれることを確認してください。

### 20:F2 [critical/bug] modules/imgproc/src/filter.simd.hpp:322 
**ROI の先頭行を基準にして入力をさらに上へずらす**

apply が渡す src は親画像の startY 行（781–785 行）です。srcRowPtr と srcBand はそこを roi.y 行と解釈するため、上側に親画素のある ROI の演算窓がずれます。例えば y=1 の ROI と 5×5 では startY=0 なのに、親の 0 行目のために src−srcstep を参照します。

fix: 入力ポインターの親座標を startY で統一し、境界・中央バンドの双方で使ってください。

### 20:F3 [major/bug] modules/imgproc/src/box_filter.simd.hpp:1409 
**浮動小数点のインプレース処理で q03 の ROI 幅修正が失われる**

BlockSumBorderInplace に width だけを渡すため、左右とも親画像内の ROI では dx1=dx2=0 なのに、R に実画素が width 個しか入りません。BlockSumCore は width+kwidth−1 個を必要とし、右端の出力で未初期化または前の行の値を加えます。下端の親行を丸ごと保存する変更だけでは補えません。

fix: q03 と同じ width1−dx1−dx2 を渡し、同 PR の CV_32F/CV_64F のインプレース ROI テストを維持してください。

### 20:F4 [major/bug] modules/imgproc/src/filter.simd.hpp:454 
**縦アンカーが中心でなくても融合経路を選ぶ**

条件は anchor.x だけを検査します。例えば 5×5 で anchor=(2,0) の場合も融合経路が選ばれ、top、bottom、srcBand が k/2 を縦アンカーとして計算するので、出力が縦にずれます。

fix: 正規化済み anchor.y も kheight/2 と比較し、中心以外のアンカーを従来経路に戻してください。

### 20:F5 [major/bug] modules/imgproc/src/filter.simd.hpp:387 
**左右端と次のチャンクで別領域の列和を引き継ぐ**

ColumnSum は前回の末尾 k−1 行の和を保持し、幅が同じなら次の呼び出しで先頭の k−1 行を飛ばします。左端と右端の幅は同じため、右端の最初の出力に左端の末尾の行和が入ります。その後のチャンクにも誤差が残ります。

fix: 独立した side とチャンクの列処理を始める前に columnFilter.reset() を呼んでください。

### 20:F6 [major/bug] modules/imgproc/src/box_filter.simd.hpp:1558 
**16S の 3×3 平均フィルターが合計をそのまま格納する**

非 NEON の scale!=1 分岐で CV_16S だけ SKIP_SCALING を指定しています。例えば全画素が 100 のとき、融合領域の結果は平均 100 の代わりに 900 になります。

fix: APPLY_SCALING を選び、定数画像の中央で符号付き出力を確認してください。

### 20:F7 [major/bug] modules/imgproc/src/box_filter_2d.simd.hpp:250 
**8U の 3×3 SIMD 平均が端数 4/9 を切り上げる**

丸めバイアスが 4 から 5 にずれています。9 画素の和が 4 なら (4+5)×7282 の上位 16 ビットは 1 ですが、4/9 の最近整数は 0 です。スカラー計算と一致しません。

fix: バイアスを 4 にして、取り得る和 0～2295 を整数参照式と比較してください。

### 20:F8 [major/bug] modules/imgproc/src/box_filter_2d.simd.hpp:492 
**8U の 5×5 SIMD 平均が一部の画素和で 1 大きい**

係数 5244 を使うと、25 画素の和が 4687 のとき floor((4687+12)×5244/131072)=188 になります。スカラー側の (4687+12)/25 の整数商は 187 です。

fix: コメントに記載された 5243 を使い、0～6375 の和で BoxTailDiv25 と一致することを確認してください。

### 20:F9 [major/bug] modules/imgproc/src/filter.simd.hpp:460 
**融合処理が完了しても remainingInputRows() が減らない**

この早期 return は dstY だけを更新します。remainingInputRows() は endY−startY−rowCount なので、全行を渡して出力が完了しても入力全体が残っていると報告します。start/proceed を使い入力残数を見て次の呼び出しを決める利用側と整合しません。

fix: 融合経路でも消費した入力行数を状態に反映し、最終 proceed 後の入力・出力残数が両方ゼロになることを検証してください。

### 20:F10 [major/bug] modules/imgproc/src/box_filter.simd.hpp:1359 
**親画像幅を使う退避バイト数が int であふれる**

snapStep は親画像の行バイト数を int で計算し、さらに dy2*snapStep も int で評価してから確保関数に渡します。親の 1 行が 512 MiB、下端で 4 行を退避する場合、ROI 自体が細くても必要量の 2 GiB を表現できません。コピー先オフセットにも同じ乗算があります。

fix: 行幅と退避行の積・オフセットを先頭から size_t で計算し、確保とコピーで同じ検査済みの値を使ってください。

### 20:F11 [minor/performance] modules/imgproc/src/box_filter.simd.hpp:1357 
**別出力の BlockSum にも行幅分の一時領域を二つ確保する**

従来は別出力なら主にカーネル幅分の境界バッファで済んでいました。今回 border と inplaceDst をどちらも bufWidth に比例して確保するため、横長の多チャネル浮動小数点画像で作業メモリが増えます。

fix: 別出力の境界バッファを必要な幅に限定し、立ち上がりの行では出力への書き込みを省けるか検討してください。
