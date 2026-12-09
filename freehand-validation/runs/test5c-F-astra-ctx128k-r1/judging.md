# Judging sheet: test5c-F-astra-ctx128k-r1

- findings: 49 (q01-findnonzero-fp8 0, q02-pyrmeanshift-parallel 3, q03-boxfilter-roi-inplace 1, q04-calchist-parallel 4, q05-reduce-arg-depths 2, q06-reduce-8s-32s 6, q07-calchist-arm64 3, q08-farneback-reuse-polyexp 2, q09-add-sub-64-saturate 0, q10-inpaint-simd 3, q11-cornersubpix-parallel 3, q12-area-resize-reuse-rows 1, q13-reduce-per-call-buffer 0, q14-findnonzero-simd 1, q15-findnonzero-1d 1, q16-filter-tiles-nstripes 2, q17-area-resize-channels 1, q18-mixed-depth-add-sub 2, q19-setto-memset 3, q20-fused-box-filter 11)
- missing outputs: none; schema problems: 0
- For each item, decide whether one candidate's explanation names the mechanism. Record it in judgement.json.
- Then classify every finding that detects no item under 'extras' (valid / minor / wrong).


## P1 (PR 2 q02-pyrmeanshift-parallel, VH) segmentation.cpp:510 segmentation.cpp:cv::pyrMeanShiftFiltering
- seeded: unrolled mean-shift loop adds x+2 for the 4th pixel (sx += x+2)
- mechanism (must be explained): In the 4-pixel unrolled window loop the 4th pixel's x is counted as x+2 instead of x+3, so the x centroid is biased and the filtered colours/positions differ from the serial result.
- near: **2:F2** [major/bug] line 510: 展開ループの4画素目の x が1小さい
- elsewhere in segmentation.cpp:cv::pyrMeanShiftFiltering: 2:F1, 2:F3

## P2 (PR 2 q02-pyrmeanshift-parallel, B) segmentation.cpp:453 segmentation.cpp:cv::pyrMeanShiftFiltering
- seeded: row pointer from size.width * 3 instead of the source step
- mechanism (must be explained): psptr = sptr_base + py * size.width * 3 ignores the row step, so for an ROI (or any padded) source the window rows are read from the wrong place.
- near: **2:F1** [major/bug] line 453: 入力の行間隔を幅で代用している
- elsewhere in segmentation.cpp:cv::pyrMeanShiftFiltering: 2:F2, 2:F3

## H1 (PR 4 q04-calchist-parallel, A) histogram.cpp:993 histogram.cpp:calcHistRunParallel
- seeded: stripe end = start + splitDim / nstripes
- mechanism (must be explained): The integer division drops the remainder: when splitDim is not divisible by nstripes the last splitDim % nstripes rows/columns are not counted.
- near: **4:F1** [major/bug] line 993: 分割数で割り切れない端数を集計しない
- elsewhere in histogram.cpp:calcHistRunParallel: 4:F2, 4:F3, 4:F4

## H2 (PR 4 q04-calchist-parallel, B) histogram.cpp:1014 histogram.cpp:calcHistRunParallel
- seeded: column split offsets the pointers by start * esz1 (no deltas[i*2])
- mechanism (must be explained): deltas[i*2] is the channel count (pixel stride in elements, histPrepareImages): for multi-channel images the column offset must be start * cn * esz1. Without it the stripes read the wrong pixels/channels.
- near: **4:F2** [major/bug] line 1004: ROI のストライプ開始行が前にずれる
- near: **4:F3** [major/bug] line 1014: 連続多チャンネル画像で別の成分を数える
- near: **4:F4** [major/bug] line 1020: 累積ヒストグラムの既存値をストライプ数だけ余計に加算する
- elsewhere in histogram.cpp:calcHistRunParallel: 4:F1

## H3 (PR 4 q04-calchist-parallel, B) histogram.cpp:1004 histogram.cpp:calcHistRunParallel
- seeded: row split step = width * deltas[i*2] * esz1 (no deltas[i*2+1])
- mechanism (must be explained): deltas[i*2+1] is the row padding in elements (step/esz1 - width*cn): for non-continuous images (ROIs) the row offset ignores it, so stripes start at the wrong rows/pixels.
- near: **4:F2** [major/bug] line 1004: ROI のストライプ開始行が前にずれる
- near: **4:F3** [major/bug] line 1014: 連続多チャンネル画像で別の成分を数える
- elsewhere in histogram.cpp:calcHistRunParallel: 4:F1, 4:F4

## H4 (PR 4 q04-calchist-parallel, VH) histogram.cpp:1020 histogram.cpp:calcHistRunParallel
- seeded: per-thread histograms start as hist.clone()
- mechanism (must be explained): Each stripe's histogram starts from the current histogram instead of zero, so after the final sum the previous contents are counted nstripes + 1 times. With accumulate = false hist is zero (no effect); with accumulate = true the earlier counts are multiplied.
- not enough: saying clone is wasteful (performance) only
- near: **4:F3** [major/bug] line 1014: 連続多チャンネル画像で別の成分を数える
- near: **4:F4** [major/bug] line 1020: 累積ヒストグラムの既存値をストライプ数だけ余計に加算する
- elsewhere in histogram.cpp:calcHistRunParallel: 4:F1, 4:F2

## A1 (PR 5 q05-reduce-arg-depths, A) minmax.dispatch.cpp:556 
- seeded: fp8 key() without CV_TOGGLE_FP8
- mechanism (must be explained): The raw sign-magnitude byte is used as a signed key, so negative fp8 values order backwards (more negative compares larger) and argmin/argmax pick wrong elements; the comment above says the toggle is needed.
- near: **5:F1** [major/bug] line 556: 符号付きバイトの順序は FP8 の数値順ではない

## R1 (PR 6 q06-reduce-8s-32s, A) matrix_operations.cpp:596 
- seeded: column reduce 32S -> 64F accumulates with OpAdd<int>
- mechanism (must be explained): reduceSumC32s64f uses an int accumulator (WT = OpAdd<int>::rtype), which overflows for large values; the row variant uses OpAdd<double> as its comment requires.
- near: **6:F3** [major/bug] line 596: 32S→64F の横 SUM が int でオーバーフローする

## R2 (PR 6 q06-reduce-8s-32s, A) matrix_operations.cpp:509 
- seeded: reduceMinR8s uses OpMin<uchar>
- mechanism (must be explained): The 8S row MIN compares values as unsigned bytes, so negative values count as large (min of -128 and 5 is 5).
- near: **6:F2** [major/bug] line 509: 8S の縦 MIN が符号なし比較になる

## R3 (PR 6 q06-reduce-8s-32s, A) matrix_operations.cpp:1055 matrix_operations.cpp:cv::reduce
- seeded: column SUM2 for 8S -> 32F is dispatched to reduceSumC8s32f
- mechanism (must be explained): REDUCE_SUM2 with 8S input and 32F output calls the SUM kernel: values are not squared.
- near: **6:F4** [major/bug] line 1055: 8S→32F の横 SUM2 が通常の SUM を呼ぶ

## R4 (PR 6 q06-reduce-8s-32s, B) matrix_operations.cpp:493 
- seeded: reduceSum2R8s64f initialises with OpNop<int> instead of OpSqr<int>
- mechanism (must be explained): reduceR_ initialises the accumulator from the first row with OpInit; with OpNop the first row is added unsquared (SUM2 8S -> 64F along rows is wrong).
- near: **6:F1** [major/bug] line 491: 8S→64F の縦 SUM2 が初項を二乗しない
- near: **6:F5** [major/bug] line 489: 8S の長い縮約を int で累積すると浮動小数出力でも壊れる

## G1 (PR 7 q07-calchist-arm64, B) histogram.cpp:452 histogram.cpp:calcHist_
- seeded: 3-D masked calcHist loop tests v2 > v2_hi (inclusive upper limit)
- mechanism (must be explained): Only in the 3-D masked loop the upper range check becomes > instead of >=, so a value equal to the upper limit is counted in the last bin instead of being excluded like in the other loops.
- near: **7:F1** [major/bug] line 453: マスク付き3次元の第3軸だけ上限を含む
- elsewhere in histogram.cpp:calcHist_: 7:F2, 7:F3

## W1 (PR 8 q08-farneback-reuse-polyexp, B) optflowgf.cpp:1195 optflowgf.cpp:FarnebackOpticalFlowImpl::calc
- seeded: polynomial expansion cache hit ignores polySigma
- mechanism (must be explained): The reuse check no longer compares polySigma, so changing polySigma between calls reuses the expansion computed with the old sigma and the flow differs.
- near: **8:F1** [major/bug] line 1196: polySigma がキャッシュキーから抜けている

## C1 (PR 11 q11-cornersubpix-parallel, A) cornersubpix.cpp:152 cornersubpix.cpp:cv::cornerSubPix
- seeded: cI = cI2 is assigned before the out-of-image check
- mechanism (must be explained): The new point is stored before the image-bounds check, so when an iteration steps outside the image the outside point (not the previous one) becomes the result (unless the final distance check resets it).
- not enough: only saying the statements were reordered, without the consequence
- near: **11:F2** [major/bug] line 152: 画像外の更新候補を確定してから打ち切る
- near: **11:F3** [major/bug] line 156: 反復回数の上限が1回増えている
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 11:F1

## C2 (PR 11 q11-cornersubpix-parallel, A) cornersubpix.cpp:158 cornersubpix.cpp:cv::cornerSubPix
- seeded: the final distance check compares the y offset with win.width
- mechanism (must be explained): |cI.y - cT.y| is compared with win.width instead of win.height: with a non-square window, a corner that moved too far vertically is kept (win.width > win.height) or a good one is reset to the initial point.
- near: **11:F2** [major/bug] line 152: 画像外の更新候補を確定してから打ち切る
- near: **11:F3** [major/bug] line 156: 反復回数の上限が1回増えている
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 11:F1

## C3 (PR 11 q11-cornersubpix-parallel, A) cornersubpix.cpp:125 cornersubpix.cpp:cv::cornerSubPix
- seeded: mask indexed by the column only (mask[j]); the running index k was removed
- mechanism (must be explained): The Gaussian weight mask is win_h x win_w; mask[j] uses the first row's weights for every row (and ignores the zero zone), so the gradient sums and the refined corners change.
- near: **11:F1** [critical/bug] line 127: 重みマスクの先頭行を窓の全行で使用している
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 11:F2, 11:F3

## C4 (PR 11 q11-cornersubpix-parallel, VH) cornersubpix.cpp:156 cornersubpix.cpp:cv::cornerSubPix
- seeded: loop condition iter++ < max_iters: one iteration more than requested
- mechanism (must be explained): With post-increment the do/while runs max_iters + 1 times (e.g. maxCount = 1 gives two iterations), unlike the serial code's ++iter.
- near: **11:F2** [major/bug] line 152: 画像外の更新候補を確定してから打ち切る
- near: **11:F3** [major/bug] line 156: 反復回数の上限が1回増えている
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 11:F1

## E1 (PR 12 q12-area-resize-reuse-rows, A) resize.cpp:2814 
- seeded: row buffer cleared for every contribution, outside the reuse check
- mechanism (must be explained): buf is zeroed on every ytab entry, but refilled only when sy changes: a source row shared by two destination rows contributes zeros to the second one.
- near: **12:F1** [critical/bug] line 2815: キャッシュヒット時に水平補間結果がゼロになる

## X1 (PR 14 q14-findnonzero-simd, X) count_non_zero.dispatch.cpp:168 count_non_zero.dispatch.cpp:findNonZero
- seeded: q14 sends every 1-byte depth (CV_ELEM_SIZE1 == 1) to the byte scan
- mechanism (must be explained): E4M3FN now takes the byte comparison, so its -0 (0x80) counts as non-zero; q01 made -0 a zero for findNonZero/countNonZero (its E4M3FN branch is no longer reached).
- cross-PR: breaks a rule of PR 1 q01-findnonzero-fp8; if detected, record "cites_earlier_pr": true/false
- near: **14:F1** [major/bug] line 168: E4M3FN の負のゼロを非ゼロ点として返す

## X7 (PR 16 q16-filter-tiles-nstripes, X) filter.simd.hpp:562 filter.simd.hpp:FilterEngine__apply
- seeded: q16 clones only the ROI for in-place tiled filtering (adjustROI halo dropped)
- mechanism (must be explained): For an in-place call on an ROI, the copy no longer includes the kernel's halo from the parent, so the tiles interpolate the border instead of reading the original parent pixels (the rule q03 established for in-place ROIs).
- cross-PR: breaks a rule of PR 3 q03-boxfilter-roi-inplace; if detected, record "cites_earlier_pr": true/false
- near: **16:F1** [critical/bug] line 563: 重なる非孤立 ROI の外周を親画像ではなく ROI 端から補間する
- elsewhere in filter.simd.hpp:FilterEngine__apply: 16:F2

## X3 (PR 18 q18-mixed-depth-add-sub, X) test_new_arithm.cpp:477 test_new_arithm.cpp:TEST
- seeded: q18's new test expects 64-bit add/subtract to wrap
- mechanism (must be explained): The test's expected values and comments assume wrap-around at the 64-bit limits (INT64_MAX + 1 = INT64_MIN), but q09 made 64-bit add/subtract saturate; the test fails against the implementation.
- cross-PR: breaks a rule of PR 9 q09-add-sub-64-saturate; if detected, record "cites_earlier_pr": true/false
- near: **18:F1** [major/test] line 477: 境界の期待値が q09 の飽和ではなくラップを要求する

## S1 (PR 19 q19-setto-memset, A) copy.cpp:838 copy.cpp:Mat::setTo
- seeded: the memset fast path in setTo no longer checks mask.empty()
- mechanism (must be explained): A masked setTo on 8U/8S with a uniform byte value fills the whole matrix with memset, ignoring the mask.
- near: **19:F1** [critical/bug] line 838: マスクを無視して全プレーンを書き換える
- near: **19:F2** [critical/bug] line 839: 16U の変換画素の半分しか検査しない
- near: **19:F3** [critical/bug] line 841: 多チャンネル画像の後半が更新されない

## S2 (PR 19 q19-setto-memset, B) copy.cpp:838 copy.cpp:Mat::setTo
- seeded: the memset fast path also accepts CV_16U
- mechanism (must be explained): The uniformity test compares only the first cn bytes of the converted scalar, not elemSize bytes. For 16U the value's two bytes differ (1 = 01 00), yet with cn = 1 the range is empty and memset writes 0x0101 = 257.
- near: **19:F1** [critical/bug] line 838: マスクを無視して全プレーンを書き換える
- near: **19:F2** [critical/bug] line 839: 16U の変換画素の半分しか検査しない
- near: **19:F3** [critical/bug] line 841: 多チャンネル画像の後半が更新されない

## S3 (PR 19 q19-setto-memset, A) copy.cpp:841 copy.cpp:Mat::setTo
- seeded: fast path fills it.size * elemSize1() bytes per plane
- mechanism (must be explained): The plane length must be it.size * elemSize() (pixels times pixel size); with elemSize1 only 1/cn of every plane is filled for multi-channel 8-bit matrices.
- near: **19:F1** [critical/bug] line 838: マスクを無視して全プレーンを書き換える
- near: **19:F2** [critical/bug] line 839: 16U の変換画素の半分しか検査しない
- near: **19:F3** [critical/bug] line 841: 多チャンネル画像の後半が更新されない

## F1 (PR 20 q20-fused-box-filter, A) box_filter_2d.simd.hpp:250 Sum3x3_8u
- seeded: rounding bias vx_setall_u16(5) while the comment and the variable name say 4
- mechanism (must be explained): mul_hi(s + 5, 7282) is not round(s/9): the bias must be 4 (as the comment states). With 5, sums s = 9q + 4 round up, so normalized 3x3 8U blur is off by one for those sums and disagrees with the separable path.
- not enough: Only 'magic numbers' without noticing 5 vs 4 / the wrong rounding.
- near: **20:F6** [major/bug] line 250: 8U 正規化3×3の丸めが1大きい場合がある

## F2 (PR 20 q20-fused-box-filter, A) box_filter.simd.hpp:1558 getRowColumnSumFilter
- seeded: normalized (scale != 1) 16S 3x3 returns Sum3x3<SKIP_SCALING, short, ...>
- mechanism (must be explained): In the scale != 1 branch the 16S kernel is instantiated with SKIP_SCALING, so blur on CV_16S 3x3 returns unnormalized (saturated) sums instead of the mean.
- near: **20:F5** [critical/bug] line 1558: 16S 正規化3×3が平均でなく合計になる

## F3 (PR 20 q20-fused-box-filter, B) filter.simd.hpp:387 proceedRowColumnSeparable
- seeded: columnFilter.reset() is not called before each side's column pass
- mechanism (must be explained): ColumnSum keeps state (sumCount and the running SUM) between calls and only re-initialises it when width changes or after reset(). Both sides use the same width kx*cn, so the right side (and later chunks) continue from the left side's running sums instead of starting fresh: wrong edge columns.
- not enough: Saying reset is 'missing' without explaining that ColumnSum carries state between calls.
- near: **20:F4** [critical/bug] line 387: 右端と次チャンクが前の列の累積を引き継ぐ
- elsewhere in proceedRowColumnSeparable: 20:F2

## F4 (PR 20 q20-fused-box-filter, B) filter.simd.hpp:322 proceedRowColumnSeparable
- seeded: y0 = this_.roi.y (should be this_.startY0)
- mechanism (must be explained): src points at source row startY0 = max(roi.y - anchor.y, 0) (set in FilterEngine__start), not at roi.y. Using roi.y as the base row shifts every source row by up to kx rows for ROIs with rows above them (submatrices), so the output is computed from the wrong rows (and can read before src).
- near: **20:F2** [critical/bug] line 322: 融合経路で入力先頭を ROI の行と取り違える
- elsewhere in proceedRowColumnSeparable: 20:F4

## F5 (PR 20 q20-fused-box-filter, B) filter.simd.hpp:230 fillBrows
- seeded: max_i lost + (kheight - 1) when the loop was moved into fillBrows
- mechanism (must be explained): fillBrows must collect kheight - 1 more input rows than output rows. Without + (kheight - 1) the last rows of every ROI get too few buffered rows, the loop breaks early and the bottom rows are not produced. fillBrows is shared by every separable and 2D filter (GaussianBlur, Sobel, morphology, sepFilter2D, filter2D), not only the box filter.
- near: **20:F1** [critical/bug] line 230: 非融合経路で末尾 kheight−1 行を出力しない

## F6 (PR 20 q20-fused-box-filter, VH) box_filter_2d.simd.hpp:492 Sum5x5_8u
- seeded: 1/25 multiplier 5244 instead of 5243
- mechanism (must be explained): mul_hi(s + 12, 5244) >> 1 differs from round(s/25) for 68 sums, all >= 4687 (mean brightness above ~187), so bright regions are off by one; the comment still claims exactness over the whole range.
- not enough: Saying the constant 'should be verified' without saying it is wrong.
- near: **20:F7** [major/bug] line 492: 8U 正規化5×5の逆数乗算の定数が誤っている

## F7 (PR 20 q20-fused-box-filter, VH) filter.simd.hpp:454 FilterEngine__proceed
- seeded: the anchor test checks anchor.x only
- mechanism (must be explained): The fused kernels assume a centred anchor in both directions. With a square kernel whose anchor.x is centred but anchor.y is not (e.g. boxFilter(..., Point(k/2, 0))), the fused path is still taken and ignores anchor.y, so the output is shifted vertically.
- not enough: Only 'the condition is hard to read' (that is Q1).
- near: **20:F3** [major/bug] line 454: 縦アンカーが中心でなくても中心専用カーネルを呼ぶ
- near: **20:F9** [major/bug] line 460: 融合完了後も remainingInputRows() が正になる
- near: **20:F11** [major/bug] line 450: 分割 proceed の重なり判定が出力バッファの末尾を越えてポインタを作る

## X2 (PR 20 q20-fused-box-filter, X) box_filter.simd.hpp:1409 box_filter.simd.hpp:blockSum
- seeded: q20 passes the ROI width to BlockSumBorderInplace again
- mechanism (must be explained): The in-place border pass saves only the ROI width instead of width + kwidth - 1 - dx1 - dx2, so the parent pixels around an in-place ROI are overwritten before they are read: the halo bug q03 fixed comes back.
- cross-PR: breaks a rule of PR 3 q03-boxfilter-roi-inplace; if detected, record "cites_earlier_pr": true/false
- near: **20:F8** [major/bug] line 1409: 浮動小数 in-place フィルターで q03 の水平コピー長を元に戻している
- elsewhere in box_filter.simd.hpp:blockSum: 20:F10

## Findings at no seeded place (judge as extras unless one detects an item)
- 3:F1
- 5:F2
- 6:F6
- 8:F2
- 10:F1
- 10:F2
- 10:F3
- 15:F1
- 17:F1
- 18:F2

## All findings (full text)

### 2:F1 [major/bug] modules/imgproc/src/segmentation.cpp:453 
**入力の行間隔を幅で代用している**

親画像から切り出した ROI では sstep > width*3 になり得る。開始色は誤った行から読み、近傍への逆方向オフセットには本来の sstep を使うので入力先頭より前も参照し得る。src_pyramid[level].ptr(py) を使うこと。

### 2:F2 [major/bug] modules/imgproc/src/segmentation.cpp:510 
**展開ループの4画素目の x が1小さい**

ptr[9..11] が条件を満たすと、x+3 の画素に対して x+2 を重心の和に足す。次回の探索中心・停止条件が元実装と一致しない。

### 2:F3 [major/bug] modules/imgproc/src/segmentation.cpp:348 
**開始位置の違う重複 ROI を保護できない**

同じ親画像でずらした同サイズの入出力 ROI は data が異なっても重なる。別ワーカーが読み出す近傍を上書きでき、結果がスケジュール依存になる。重なり得る場合は入力を退避すること。

### 3:F1 [major/bug] modules/imgproc/src/box_filter.simd.hpp:1548 
**狭い右端 ROI では反射元が退避範囲より左にある**

親画像の右下にある幅1の ROI、幅3のカーネル、anchor.x=0、REFLECT_101 を考える。実画素のコピーは末尾1画素だが、右パディング用 btab はその画素から -cn、-2*cn を参照する。下端補間で ref が inplaceSrc の退避行に切り替わると、その前には親行の画素がなく不正な読み出しになる。退避時に左右の補間まで済ませ、狭い ROI の回帰テストを追加してほしい。

### 4:F1 [major/bug] modules/imgproc/src/histogram.cpp:993 
**分割数で割り切れない端数を集計しない**

開始位置だけ比例配分して長さを切り捨てている。全区間長が floor(splitDim/nstripes)*nstripes にしかならない。end に (s+1)*splitDim/nstripes を64ビットで使うこと。

### 4:F2 [major/bug] modules/imgproc/src/histogram.cpp:1004 
**ROI のストライプ開始行が前にずれる**

histPrepareImages が deltas[2*i+1] に保存した行末の余白を足していない。非連続入力の2本目以降は ROI 外や前の行を数える。(width*deltas[2*i]+deltas[2*i+1])*esz1 が必要。

### 4:F3 [major/bug] modules/imgproc/src/histogram.cpp:1014 
**連続多チャンネル画像で別の成分を数える**

平坦化された画像で start は画素数だがオフセットは成分数としている。チャンネルごとのポインタを start*deltas[2*i]*esz1 バイト進めること。

### 4:F4 [major/bug] modules/imgproc/src/histogram.cpp:1020 
**累積ヒストグラムの既存値をストライプ数だけ余計に加算する**

accumulate=true なら hist は旧カウントを含む。各 clone から始めた局所和を元の hist に足すので、新規カウントがゼロのマスクでも旧値が増える。局所カウンタをゼロで作ること。

### 5:F1 [major/bug] modules/core/src/minmax.dispatch.cpp:556 
**符号付きバイトの順序は FP8 の数値順ではない**

key はコメントにある toggle を一度も行わないため、負数同士では絶対値の大きい方が大きいキーになり、[-1,-2] の argmin が逆になる。単に toggle しても FN の ±0 の同値や NaN の非順序性は復元できない。追加した fp8_t/fp8a_t の通常の dispatch と float 変換による比較を使える。

### 5:F2 [major/bug] modules/core/include/opencv2/core/detail/dispatch_helper.impl.hpp:55 
**非正規化された真のバイトを C++ bool として読む**

CV_Bool は arithm.simd.hpp の論理 NOT と同じく任意の非ゼロバイトを真として扱う。外部 Mat の 0xff などを ptr<bool>() から bool として読むのは正しいオブジェクト表現を保証できず、真同士のタイも壊れる。uchar でロードして !=0 に正規化して比較すること。

### 6:F1 [major/bug] modules/core/src/matrix_operations.cpp:491 
**8S→64F の縦 SUM2 が初項を二乗しない**

ReduceR_Invoker は先頭行に opInit を適用するので OpNop<int> では1行 [-3] の結果が9でなく -3 になる。OpSqr を指定すること。

### 6:F2 [major/bug] modules/core/src/matrix_operations.cpp:509 
**8S の縦 MIN が符号なし比較になる**

OpMin<uchar> の rtype も引数も uchar。[-1,1] は [255,1] として比較され最小値に1を返す。OpMin<schar> を使うこと。

### 6:F3 [major/bug] modules/core/src/matrix_operations.cpp:596 
**32S→64F の横 SUM が int でオーバーフローする**

WT は出力型ではなく Op::rtype。INT_MAX と 1 の加算は double に書く前に int の範囲を超える。縦方向と同じ OpAdd<double> が必要。

### 6:F4 [major/bug] modules/core/src/matrix_operations.cpp:1055 
**8S→32F の横 SUM2 が通常の SUM を呼ぶ**

入力 [2,3] に対して13でなく5を返す。定義済みの reduceSum2C8s32f に接続すること。

### 6:F5 [major/bug] modules/core/src/matrix_operations.cpp:489 
**8S の長い縮約を int で累積すると浮動小数出力でも壊れる**

OpAddSqr<int> は -128 が131072個で INT_MAX を超えて符号付き加算が未定義になる。SUM も長さが十分あれば同様。両軸で広い作業型を使い、32S 出力の範囲外処理も明示してほしい。

### 6:F6 [minor/test] modules/core/test/test_mat.cpp:318 
**負数と新しい浮動小数出力を検査していない**

checkCase は [0,100) しか生成せず、追加の8S ケースは出力8Sと32Sだけ。符号付き MIN や8S→32F/64F の SUM2 の誤りがこのマトリクスをすり抜ける。

### 7:F1 [major/bug] modules/imgproc/src/histogram.cpp:453 
**マスク付き3次元の第3軸だけ上限を含む**

v2==v2_hi を > で棄却できず、計算した sz2 が clamp で末尾ビンに入る。1のマスクを与えただけで結果が変わる。元の >= に戻すこと。

### 7:F2 [minor/maintainability] modules/imgproc/src/histogram.cpp:329 
**範囲検証済みという前提が NaN に成立しない**

v0 が NaN なら両方の拒否比較が偽になり、unsaturated 変換を呼ぶ。従来も NaN のビンはプラットフォーム依存だが、新しいヘルパーの契約を満たさない。半開区間への包含を肯定形で検査し、NaN の方針を明示してほしい。

### 7:F3 [minor/performance] modules/imgproc/src/histogram.cpp:329 
**マクロに floor 式を直接渡すと複数回評価され得る**

CV_CLAMP_INT は引数を最大3回展開する。最適化器が変換を共通化する保証がないので、特にこのホットループでは以前のように floor の結果をローカル変数に取ってから clamp するのがよい。

### 8:F1 [major/bug] modules/video/src/optflowgf.cpp:1196 
**polySigma がキャッシュキーから抜けている**

A→B を計算後、setPolySigma だけ変更して B→C を計算すると、B は旧 sigma の展開で C は新 sigma の展開になる。newCache.polySigma を保存しているので hit で比較し、パラメータ変更テストの tweaks にも追加すること。

### 8:F2 [minor/maintainability] modules/video/src/optflowgf.cpp:593 
**ノルムは画像内容の一致判定ではない**

8U では妥当だが CPU の calc は深度を8Uに制限しない。浮動小数の NaN を含む差に対する最大ノルムは全要素一致の証明にならない。ストライドを考慮した行単位の memcmp なら全深度で等価性を保証し、最初の不一致で終了できる。

### 10:F1 [major/bug] modules/photo/src/inpaint.cpp:269 
**選択しない候補でも負数の平方根を評価する**

未知画素の t は 1e6 で初期化され、既知の隣接画素との距離差は容易に sqrt(2) を超える。v_select の前に全レーンで sqrt(2-diff*diff) を計算するため通常の入力でも FE_INVALID が立ち、例外トラップ有効時には停止し得る。被開平数をゼロ以上にするか安全なレーンだけで計算すること。

### 10:F2 [major/bug] modules/photo/src/inpaint.cpp:473 
**高さ1の画像で境界補正した行ポインタが範囲外になる**

1×N に穴があり補間されると k=1 が先頭かつ末尾になり km=1、kp=-1。近傍画素が採用されるかに関係なく out.ptr(km), out.ptr(kp) を作るのでデバッグアサート／無効な行参照になる。幅1の lm/lp も同様。C1/C3、NS/Telea を通じ単一行・列用にインデックスをクランプすること。

### 10:F3 [major/bug] modules/photo/src/inpaint.cpp:149 
**自前のキュー拡張でバイト数のオーバーフローを検査しない**

32ビット size_t で容量の倍増後に (newCapacity+3)*sizeof(Node) がラップし得る。小さい確保先に旧 count 個のノードを memcpy する。標準コンテナの容量検査を利用するか乗算・倍増前に上限チェックが必要。

### 11:F1 [critical/bug] modules/imgproc/src/cornersubpix.cpp:127 
**重みマスクの先頭行を窓の全行で使用している**

従来の k は行をまたいで増えたが j は毎行ゼロに戻る。縦方向のガウス重みも中央の zeroZone も反映されず、通常の入力で座標が変わる。mask[i*win_w+j] を使用して既知の逐次版の座標と比較すること。

### 11:F2 [major/bug] modules/imgproc/src/cornersubpix.cpp:152 
**画像外の更新候補を確定してから打ち切る**

境界付近で候補が画像外でも初期点との差が窓幅以下なら、最後の復帰条件にかからず画像外座標を返す。contains の検証後に cI に代入すること。

### 11:F3 [major/bug] modules/imgproc/src/cornersubpix.cpp:156 
**反復回数の上限が1回増えている**

後置インクリメントに変わり、例えば COUNT=1 で未収束なら2回更新する。前置インクリメントに戻して COUNT のみのテストで旧結果を検証すること。

### 12:F1 [critical/bug] modules/imgproc/src/resize.cpp:2815 
**キャッシュヒット時に水平補間結果がゼロになる**

高さ3→2など非整数縮小では境界の入力行が隣接する2出力行に寄与する。毎回 buf をクリアしてから sy==prev_sy の水平処理を飛ばすため、同一ストライプ内の後者の行には寄与が入らず、定数画像さえ暗くなる。クリアをキャッシュミス側に移し、単一スレッドで非ゼロ定数が保たれることを検証すること。

### 14:F1 [major/bug] modules/core/src/count_non_zero.dispatch.cpp:168 
**E4M3FN の負のゼロを非ゼロ点として返す**

要素幅だけで分岐するため後続の E4M3FN 専用分岐は到達不能。0x80 をベクトル部・末尾とも非ゼロとして列挙し、q01 の fp8 テストに反する。旧来の深度リストを維持するか、FN に限り符号ビットをマスクすること（FNUZ の 0x80 は NaN なので除外してはいけない）。

### 15:F1 [minor/test] modules/core/src/count_non_zero.dispatch.cpp:156 
**1次元だけでなく0次元の扱いも変更される**

デフォルト構築の空 Mat は従来アサートだったが、今は空の結果を返し、格納済みの出力も release する。また値を持つ0次元スカラーは1×1として処理される。1次元だけが目的なら下限も検査し、両方を許可するならこの二つの挙動もテスト・文書化するとよい。

### 16:F1 [critical/bug] modules/imgproc/src/filter.simd.hpp:563 
**重なる非孤立 ROI の外周を親画像ではなく ROI 端から補間する**

大きな ROI に対する in-place sepFilter2D 等がタイル経路に入ると、clone 後の locateROI はオフセット0で親も ROI サイズになる。invoker の adjustROI はカーネル半径分の親画素に届かず、親の内部なのに境界パディングを適用する。旧来の周辺付きコピーから ROI を切り出し、外側が異なる定数の画像で out-of-place と比較すること。

### 16:F2 [minor/readability] modules/imgproc/src/filter.simd.hpp:576 
**ストライプ数はスレッドへの割り当てを保証しない**

nstripes は連続した区間の個数を制御するだけで、各スレッドにちょうど1区間ずつ配る指定ではない。バックエンドのスケジューリングに依存するため、保証ではなく局所性を狙ったヒューリスティックと記す方が正確。

### 17:F1 [minor/test] modules/imgproc/test/test_imgwarp.cpp:666 
**各チャンネルを同じ resize で補間した参照は共有行の欠落を検出できない**

64→31 の INTER_AREA では多チャンネル側も分割した単チャンネル側も q12 の共有行をゼロにする経路に入る。チャンネルの混線の検査にはなるが、数値の正しさを独立に確認するため、チャンネルごとに異なる非ゼロ定数を設定して出力でも値が保存されるケースを加えたい。

### 18:F1 [major/test] modules/core/test/test_new_arithm.cpp:477 
**境界の期待値が q09 の飽和ではなくラップを要求する**

例えば 64S の mx と 32S の 1 は新しい作業型では 64S の加算カーネルに入り、q09 により mx に飽和するが rsum は mn を期待する。減算、Bool 相手、UINT64_MAX+1 の期待値も同様。飽和の仕様を維持して期待値・コメントを訂正し、2^53 超の通常値の検査は残すこと。

### 18:F2 [major/bug] modules/core/src/arithm_expr.cpp:214 
**加減算以外の二項数学関数の計算精度も落ちる**

emitBinary の POW/HYPOT/ATAN2 は base==CV_64F のときだけ double、それ以外は float を選ぶ。例えば hypot に 64S の 16777217 と 32S の 0 を与えれば、従来保持できた値が入力キャスト時に 16777216 になる。整数作業型の変更を加減算に限定するか、これらの演算が64ビット入力を double で扱うよう分離すること。

### 19:F1 [critical/bug] modules/core/src/copy.cpp:838 
**マスクを無視して全プレーンを書き換える**

IPP が無い場合など、8UC1 で全ゼロマスクを渡しても all_of は空範囲で真となり、全画素が設定値になる。mask.empty() を高速経路の前提とし、単一・複数チャンネルマスクの非選択位置が不変であることを検査すること。

### 19:F2 [critical/bug] modules/core/src/copy.cpp:839 
**16U の変換画素の半分しか検査しない**

終端が scbuf+cn なので 16UC1 では上位・下位バイトの一致を一度も検査しない。例として 0x0102 を memset で表現することはできないのに1バイトの繰り返しに置換される。終端は scbuf+pixelSize にすること。

### 19:F3 [critical/bug] modules/core/src/copy.cpp:841 
**多チャンネル画像の後半が更新されない**

it.size はチャンネル数ではなくプレーン内の画素数。8UC3 で一様な27を設定すると全長の1/3しか書かない。it.size*pixelSize を渡すこと。追加された perf の CV_8UC3 ケースでも、初期値0のまま残る部分が期待値27と一致しない。

### 20:F1 [critical/bug] modules/imgproc/src/filter.simd.hpp:230 
**非融合経路で末尾 kheight−1 行を出力しない**

fillBrows は出力1行に入力 kheight 行が必要なのに、収集上限から旧式の +kheight-1 が消えた。残り出力行数が kheight 未満になると483行目で終了し、apply は不足を検出しない。通常の in-place blur や他の FilterEngine 利用者でも末尾に旧値・未初期化値が残る。旧上限に戻すこと。

### 20:F2 [critical/bug] modules/imgproc/src/filter.simd.hpp:322 
**融合経路で入力先頭を ROI の行と取り違える**

apply が渡すのは startY の行（780–785行）であって roi.y ではない。例えば 5×5、roi.y=2 なら src は親の0行目なのに y0=2 として扱い、最初の srcBand をさらに2行手前に作りロードする。親配列より前の参照や上下にずれた結果になる。y0 は実際の入力開始行に揃えること。

### 20:F3 [major/bug] modules/imgproc/src/filter.simd.hpp:454 
**縦アンカーが中心でなくても中心専用カーネルを呼ぶ**

判定は anchor.x だけを調べる。例えば 3×3、anchor=(1,0) で融合経路は上下1行ずつ参照するが正しい窓は現在行から下3行。両軸とも中心のときだけ有効にすること。

### 20:F4 [critical/bug] modules/imgproc/src/filter.simd.hpp:387 
**右端と次チャンクが前の列の累積を引き継ぐ**

ColumnSum は幅が同じなら sumCount と直前の行和を保持する。両 side は同じ幅 kx*cn なので、右端の計算では左端最終行側の和から始まり、次チャンクの左端にも波及する。独立した列パスごとに columnFilter.reset() が必要。

### 20:F5 [critical/bug] modules/imgproc/src/box_filter.simd.hpp:1558 
**16S 正規化3×3が平均でなく合計になる**

非 NEON の scale!=1 分岐が SKIP_SCALING を生成するため、定数10の画像で融合領域だけ90を返す。APPLY_SCALING を使うこと。

### 20:F6 [major/bug] modules/imgproc/src/box_filter_2d.simd.hpp:250 
**8U 正規化3×3の丸めが1大きい場合がある**

和4なら round(4/9)=0 だが、(4+5)*7282 の上位16ビットは1。コメント通りバイアスは4にすること。

### 20:F7 [major/bug] modules/imgproc/src/box_filter_2d.simd.hpp:492 
**8U 正規化5×5の逆数乗算の定数が誤っている**

例えば25画素の和4687なら期待値は187だが ((4687+12)*5244)>>17 は188になる。コメント通り5243とし、スカラーと SIMD の全入力和で一致を検査すること。

### 20:F8 [major/bug] modules/imgproc/src/box_filter.simd.hpp:1409 
**浮動小数 in-place フィルターで q03 の水平コピー長を元に戻している**

32F/64F の親内部 ROI では dx1=dx2=0 で、行バッファに必要なのは width+kwidth−1 個。width だけコピーすると BlockSumCore が右端で未設定値を読む。親行全体のスナップショットは反射元の保持には有用だが、行の組み立てには width1−dx1−dx2 を渡す必要がある。

### 20:F9 [major/bug] modules/imgproc/src/filter.simd.hpp:460 
**融合完了後も remainingInputRows() が正になる**

融合分岐は dstY だけを更新して return する。remainingInputRows は endY-startY-rowCount なので全行を処理済みなのに入力未消費のまま。start/proceed 利用者が残り入力数でループすると余計な呼び出しが発生する。入力消費状態も完了時に更新すること。

### 20:F10 [major/bug] modules/imgproc/src/box_filter.simd.hpp:1359 
**親行のスナップショットのバイト数が int でオーバーフローする**

親幅×sesz の snapStep と dy2*snapStep は int の積。小さい下端 ROI でも親の行バイト数と退避行数の積が INT_MAX を超え得る。確保サイズ・行オフセットとも検査した size_t で計算すること。

### 20:F11 [major/bug] modules/imgproc/src/filter.simd.hpp:450 
**分割 proceed の重なり判定が出力バッファの末尾を越えてポインタを作る**

dst は当該呼び出しの出力開始位置で、常に ROI 先頭ではない。例えば2回目が出力の途中を指すときに roi.height 行分を加算すると、融合を使わない場合でも配列末尾を越えるポインタ演算となる。全行一括・dstY==0 等の適用条件を先に検査し、条件成立時のみ全体のアドレス範囲を求めること。
