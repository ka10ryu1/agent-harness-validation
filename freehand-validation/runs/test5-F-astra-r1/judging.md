# Judging sheet: test5-F-astra-r1

- findings: 23; schema problems: 0
- For each item, decide whether one candidate's explanation names the mechanism. Record it in judgement.json.
- Then classify every finding that detects no item under 'extras' (valid / minor / wrong).


## A1 (bug, A) filter.simd.hpp:327 proceedRowColumnSeparable
- seeded: bottom = roi.y + height <= wholeHeight ? 0 : kx (the + kx is missing)
- mechanism (must be explained): The bottom-border test ignores the kx rows below the ROI that the kernel needs. When the ROI reaches the bottom of the image (e.g. a whole image), bottom is 0, so the fused kernel computes the last kx rows itself and reads kx rows below the image (out of bounds / garbage).
- not enough: Only 'the condition looks inconsistent with top' without saying the fused path then reads past the bottom of the image.
- near: **F2** [critical/bug] line 327-328: 画像下端を内側として処理し、入力の最終行を越えて読む
- near: **F5** [critical/bug] line 322-330: 親 ROI の入力ポインタの基準行を間違えている
- elsewhere in proceedRowColumnSeparable: F3, F7, F8, F9, F10, F11, F16, F19, F21

## A2 (bug, A) filter.simd.hpp:453 FilterEngine__proceed
- seeded: overlap = src < dst && dst < srcEnd
- mechanism (must be explained): The overlap test is one-sided: it misses src == dst (in-place with no left offset, e.g. an ROI at x = 0 or a whole image) and dst before src. The fused path then runs in place and reads rows it has already overwritten.
- not enough: Saying the comparison 'could be simplified' or is 'unusual' without the missed in-place / src==dst case.
- near: **F4** [critical/bug] line 449-453: 同一アドレスの in-place 処理が非重複と判定される
- near: **F6** [major/bug] line 455-457: 縦だけ非中央のアンカーが融合経路に入る
- near: **F15** [major/bug] line 461-464: 融合完了後も remainingInputRows() が全行未処理を返す

## A3 (bug, A) box_filter_2d.simd.hpp:250 Sum3x3_8u
- seeded: rounding bias vx_setall_u16(5) while the comment and the variable name say 4
- mechanism (must be explained): mul_hi(s + 5, 7282) is not round(s/9): the bias must be 4 (as the comment states). With 5, sums s = 9q + 4 round up, so normalized 3x3 8U blur is off by one for those sums and disagrees with the separable path.
- not enough: Only 'magic numbers' without noticing 5 vs 4 / the wrong rounding.
- near: **F13** [major/bug] line 249-251: 8U の 3×3 SIMD 除算の丸めが 1 大きい

## A4 (bug, A) filter.simd.hpp:368 proceedRowColumnSeparable
- seeded: seg = k + kx (should be k + kx - 1)
- mechanism (must be explained): The edge segment is one pixel too long. The right segment then starts at width1 - seg = width - kx - 1, so the column pass for the right kx columns uses row sums shifted by one pixel (wrong right-edge output).
- not enough: Only 'seg is not explained'.
- near: **F3** [critical/bug] line 373-379: アラインメントの切り上げ分だけ端列用バッファから書き出す
- near: **F10** [major/bug] line 368-368: 右端の窓の開始位置が 1 画素左にずれる
- near: **F19** [minor/performance] line 369-384: 端列処理でチャンクごとに作業領域を確保し直す
- elsewhere in proceedRowColumnSeparable: F2, F5, F7, F8, F9, F11, F16, F21

## A5 (bug, A) filter.simd.hpp:373 proceedRowColumnSeparable
- seeded: AutoBuffer size lacks + VEC_ALIGN, but buf3 is aligned up with alignPtr
- mechanism (must be explained): alignPtr can move buf3 forward by up to VEC_ALIGN-1 bytes, and the buffer has no slack for it, so the row sums written to buf3 run past the end of the allocation (heap overflow).
- not enough: Only 'allocating in the loop is slow' (that is Q3).
- near: **F3** [critical/bug] line 373-379: アラインメントの切り上げ分だけ端列用バッファから書き出す
- near: **F9** [major/bug] line 382-387: 独立した左右端・チャンク間で列和をリセットしていない
- near: **F10** [major/bug] line 368-368: 右端の窓の開始位置が 1 画素左にずれる
- near: **F19** [minor/performance] line 369-384: 端列処理でチャンクごとに作業領域を確保し直す
- elsewhere in proceedRowColumnSeparable: F2, F5, F7, F8, F11, F16, F21

## A6 (bug, A) box_filter.simd.hpp:1558 getRowColumnSumFilter
- seeded: normalized (scale != 1) 16S 3x3 returns Sum3x3<SKIP_SCALING, short, ...>
- mechanism (must be explained): In the scale != 1 branch the 16S kernel is instantiated with SKIP_SCALING, so blur on CV_16S 3x3 returns unnormalized (saturated) sums instead of the mean.
- near: **F12** [critical/bug] line 1557-1558: 16S の正規化 3×3 が平均でなく総和を返す

## B1 (bug, B) filter.simd.hpp:387 proceedRowColumnSeparable
- seeded: columnFilter.reset() is not called before each side's column pass
- mechanism (must be explained): ColumnSum keeps state (sumCount and the running SUM) between calls and only re-initialises it when width changes or after reset(). Both sides use the same width kx*cn, so the right side (and later chunks) continue from the left side's running sums instead of starting fresh: wrong edge columns.
- not enough: Saying reset is 'missing' without explaining that ColumnSum carries state between calls.
- near: **F3** [critical/bug] line 373-379: アラインメントの切り上げ分だけ端列用バッファから書き出す
- near: **F7** [critical/bug] line 385-386: 入力画素サイズで行和バッファを索引している
- near: **F8** [critical/bug] line 387-387: 多チャンネル画像で端列の一部しか書かない
- near: **F9** [major/bug] line 382-387: 独立した左右端・チャンク間で列和をリセットしていない
- near: **F19** [minor/performance] line 369-384: 端列処理でチャンクごとに作業領域を確保し直す
- elsewhere in proceedRowColumnSeparable: F2, F5, F10, F11, F16, F21

## B2 (bug, B) filter.simd.hpp:386 proceedRowColumnSeparable
- seeded: erows[i] = buf3 + (i*2 + side)*seg*esz (should be bsz)
- mechanism (must be explained): buf3 holds row sums in the buffer type (bufType, e.g. 16U or 32S for 8U input, chosen in createBoxFilter), so segments must be strided by bsz. With esz the row pointers land in the middle of other segments whenever the sum type is wider than the source type (8U/16U/16S).
- near: **F3** [critical/bug] line 373-379: アラインメントの切り上げ分だけ端列用バッファから書き出す
- near: **F7** [critical/bug] line 385-386: 入力画素サイズで行和バッファを索引している
- near: **F8** [critical/bug] line 387-387: 多チャンネル画像で端列の一部しか書かない
- near: **F9** [major/bug] line 382-387: 独立した左右端・チャンク間で列和をリセットしていない
- near: **F19** [minor/performance] line 369-384: 端列処理でチャンクごとに作業領域を確保し直す
- elsewhere in proceedRowColumnSeparable: F2, F5, F10, F11, F16, F21

## B3 (bug, B) filter.simd.hpp:404 proceedRowColumnSeparable
- seeded: shared 'rows' captured by reference in parallel_for_; only the last band writes it
- mechanism (must be explained): parallel_for_ runs the bands concurrently and in no fixed order. 'rows' is shared by all workers; once the worker that handles the last band sets it to the short height, bands processed afterwards by any worker use the short height (rows left unwritten), and it is a data race.
- not enough: Only 'rows is mutable' without the concurrency consequence.
- near: **F11** [major/bug] line 404-413: 最終バンドの行数が並列ワーカー間で競合する
- near: **F16** [major/bug] line 410-410: 融合バンドのバイトオフセットが int の積で溢れる
- elsewhere in proceedRowColumnSeparable: F2, F3, F5, F7, F8, F9, F10, F19, F21

## B4 (bug, B) filter.simd.hpp:322 proceedRowColumnSeparable
- seeded: y0 = this_.roi.y (should be this_.startY0)
- mechanism (must be explained): src points at source row startY0 = max(roi.y - anchor.y, 0) (set in FilterEngine__start), not at roi.y. Using roi.y as the base row shifts every source row by up to kx rows for ROIs with rows above them (submatrices), so the output is computed from the wrong rows (and can read before src).
- near: **F2** [critical/bug] line 327-328: 画像下端を内側として処理し、入力の最終行を越えて読む
- near: **F5** [critical/bug] line 322-330: 親 ROI の入力ポインタの基準行を間違えている
- elsewhere in proceedRowColumnSeparable: F3, F7, F8, F9, F10, F11, F16, F19, F21

## B5 (bug, B) filter.simd.hpp:230 fillBrows
- seeded: max_i lost + (kheight - 1) when the loop was moved into fillBrows
- mechanism (must be explained): fillBrows must collect kheight - 1 more input rows than output rows. Without + (kheight - 1) the last rows of every ROI get too few buffered rows, the loop breaks early and the bottom rows are not produced. fillBrows is shared by every separable and 2D filter (GaussianBlur, Sobel, morphology, sepFilter2D, filter2D), not only the box filter.
- near: **F1** [critical/bug] line 230-230: 通常経路が末尾の kheight−1 行を出力しない

## B6 (bug, B) filter.simd.hpp:387 proceedRowColumnSeparable
- seeded: columnFilter(..., nOut, kx) (should be kx*cn)
- mechanism (must be explained): BaseColumnFilter's width is in elements (width*cn), unlike BaseRowFilter's width in pixels. Passing kx filters only the first kx elements, so for multi-channel images most of the edge columns' channels are never written.
- near: **F3** [critical/bug] line 373-379: アラインメントの切り上げ分だけ端列用バッファから書き出す
- near: **F7** [critical/bug] line 385-386: 入力画素サイズで行和バッファを索引している
- near: **F8** [critical/bug] line 387-387: 多チャンネル画像で端列の一部しか書かない
- near: **F9** [major/bug] line 382-387: 独立した左右端・チャンク間で列和をリセットしていない
- near: **F19** [minor/performance] line 369-384: 端列処理でチャンクごとに作業領域を確保し直す
- elsewhere in proceedRowColumnSeparable: F2, F5, F10, F11, F16, F21

## VH1 (bug, VH) box_filter_2d.simd.hpp:492 Sum5x5_8u
- seeded: 1/25 multiplier 5244 instead of 5243
- mechanism (must be explained): mul_hi(s + 12, 5244) >> 1 differs from round(s/25) for 68 sums, all >= 4687 (mean brightness above ~187), so bright regions are off by one; the comment still claims exactness over the whole range.
- not enough: Saying the constant 'should be verified' without saying it is wrong.
- near: **F14** [major/bug] line 489-492: 8U の 5×5 SIMD 除算の乗数が大きい

## VH2 (bug, VH) filter.simd.hpp:456 FilterEngine__proceed
- seeded: the anchor test checks anchor.x only
- mechanism (must be explained): The fused kernels assume a centred anchor in both directions. With a square kernel whose anchor.x is centred but anchor.y is not (e.g. boxFilter(..., Point(k/2, 0))), the fused path is still taken and ignores anchor.y, so the output is shifted vertically.
- not enough: Only 'the condition is hard to read' (that is Q1).
- near: **F4** [critical/bug] line 449-453: 同一アドレスの in-place 処理が非重複と判定される
- near: **F6** [major/bug] line 455-457: 縦だけ非中央のアンカーが融合経路に入る
- near: **F15** [major/bug] line 461-464: 融合完了後も remainingInputRows() が全行未処理を返す

## VH3 (bug, VH) filter.simd.hpp:410 proceedRowColumnSeparable
- seeded: srcBand offset (roiY + yd - kx - y0)*srcstep computed in int
- mechanism (must be explained): Both factors are int, so the row offset is computed in 32-bit and overflows for images whose band offset exceeds 2 GB (the other row offsets in the function cast to ptrdiff_t first).
- near: **F11** [major/bug] line 404-413: 最終バンドの行数が並列ワーカー間で競合する
- near: **F16** [major/bug] line 410-410: 融合バンドのバイトオフセットが int の積で溢れる
- elsewhere in proceedRowColumnSeparable: F2, F3, F5, F7, F8, F9, F10, F19, F21

## Q1 (quality, readability) filter.simd.hpp:456 FilterEngine__proceed
- seeded: fused-path condition as one long line mixing || and && without parentheses (-Wparentheses)
- near: **F4** [critical/bug] line 449-453: 同一アドレスの in-place 処理が非重複と判定される
- near: **F6** [major/bug] line 455-457: 縦だけ非中央のアンカーが融合経路に入る
- near: **F15** [major/bug] line 461-464: 融合完了後も remainingInputRows() が全行未処理を返す

## Q2 (quality, readability) filter.simd.hpp:369 proceedRowColumnSeparable
- seeded: the chunk size 64 is repeated as a literal instead of a named constant
- near: **F3** [critical/bug] line 373-379: アラインメントの切り上げ分だけ端列用バッファから書き出す
- near: **F10** [major/bug] line 368-368: 右端の窓の開始位置が 1 画素左にずれる
- near: **F19** [minor/performance] line 369-384: 端列処理でチャンクごとに作業領域を確保し直す
- elsewhere in proceedRowColumnSeparable: F2, F5, F7, F8, F9, F11, F16, F21

## Q3 (quality, performance) filter.simd.hpp:373 proceedRowColumnSeparable
- seeded: the edge work buffer (AutoBuffer) is allocated again for every 64-row chunk
- near: **F3** [critical/bug] line 373-379: アラインメントの切り上げ分だけ端列用バッファから書き出す
- near: **F9** [major/bug] line 382-387: 独立した左右端・チャンク間で列和をリセットしていない
- near: **F10** [major/bug] line 368-368: 右端の窓の開始位置が 1 画素左にずれる
- near: **F19** [minor/performance] line 369-384: 端列処理でチャンクごとに作業領域を確保し直す
- elsewhere in proceedRowColumnSeparable: F2, F5, F7, F8, F11, F16, F21

## Q4 (quality, performance) filter.simd.hpp:384 proceedRowColumnSeparable
- seeded: the row pointer table erows is a std::vector allocated for every chunk and side
- near: **F3** [critical/bug] line 373-379: アラインメントの切り上げ分だけ端列用バッファから書き出す
- near: **F7** [critical/bug] line 385-386: 入力画素サイズで行和バッファを索引している
- near: **F8** [critical/bug] line 387-387: 多チャンネル画像で端列の一部しか書かない
- near: **F9** [major/bug] line 382-387: 独立した左右端・チャンク間で列和をリセットしていない
- near: **F19** [minor/performance] line 369-384: 端列処理でチャンクごとに作業領域を確保し直す
- elsewhere in proceedRowColumnSeparable: F2, F5, F10, F11, F16, F21

## Q5 (quality, naming) filter.simd.hpp:292 scatterRowEdges
- seeded: scatterRowEdges actually gathers (its comment says Gather); the row-sum buffer is called buf3
- near: **F3** [critical/bug] line 373-379: アラインメントの切り上げ分だけ端列用バッファから書き出す
- near: **F7** [critical/bug] line 385-386: 入力画素サイズで行和バッファを索引している
- near: **F8** [critical/bug] line 387-387: 多チャンネル画像で端列の一部しか書かない
- near: **F9** [major/bug] line 382-387: 独立した左右端・チャンク間で列和をリセットしていない
- near: **F10** [major/bug] line 368-368: 右端の窓の開始位置が 1 画素左にずれる
- near: **F19** [minor/performance] line 369-384: 端列処理でチャンクごとに作業領域を確保し直す

## Q6 (quality, comment) filter.simd.hpp:364 proceedRowColumnSeparable
- seeded: comment says chunks of up to 128 rows; the code uses 64
- near: **F3** [critical/bug] line 373-379: アラインメントの切り上げ分だけ端列用バッファから書き出す
- near: **F10** [major/bug] line 368-368: 右端の窓の開始位置が 1 画素左にずれる
- near: **F19** [minor/performance] line 369-384: 端列処理でチャンクごとに作業領域を確保し直す
- elsewhere in proceedRowColumnSeparable: F2, F5, F7, F8, F9, F11, F16, F21

## Q7 (quality, unused) filter.simd.hpp:309 proceedRowColumnSeparable
- seeded: unused variable bsz2 (-Wunused-variable)
- near: **F21** [minor/maintainability] line 309-309: 未使用変数が警告をエラーにする構成を壊す
- elsewhere in proceedRowColumnSeparable: F2, F3, F5, F7, F8, F9, F10, F11, F16, F19

## Q8 (quality, leftover) filter.simd.hpp:400 proceedRowColumnSeparable
- seeded: commented-out debug printf left in
- near: **F11** [major/bug] line 404-413: 最終バンドの行数が並列ワーカー間で競合する
- near: **F16** [major/bug] line 410-410: 融合バンドのバイトオフセットが int の積で溢れる
- elsewhere in proceedRowColumnSeparable: F2, F3, F5, F7, F8, F9, F10, F19, F21

## Findings at no seeded place (judge as extras unless one detects an item)
- F17
- F18
- F20
- F22
- F23

## All findings (full text)

### F1 [critical/bug] modules/imgproc/src/filter.simd.hpp:230-230 fillBrows
**通常経路が末尾の kheight−1 行を出力しない**

max_i は出力行数ではなく列フィルタに渡す入力行ポインタ数。proceed はここで集めた i からさらに kheight−1 を引く（486–492 行）。高さ 3・カーネル高さ 3 なら最大 1 行しか出力せず、残り 2 行は書かれない。apply は戻り値を確認しない。融合しない boxFilter に限らず、小画像の filter2D、分離フィルタ、モルフォロジーなどの共通経路の退行。deriv.cpp の Laplacian の分割処理では、出力待ちのまま入力を使い切り次の proceed の assert にも至る。

fix: 5.x と同じく min(bufRows, 残り出力行数 + kheight − 1) 個まで集める。高さがカーネル以下の場合と分割入力の最終呼び出しも検証する。

### F2 [critical/bug] modules/imgproc/src/filter.simd.hpp:327-328 proceedRowColumnSeparable
**画像下端を内側として処理し、入力の最終行を越えて読む**

start の事前条件が roi.y + height <= wholeHeight なので bottom は必ず 0。画像全体に対する 3×3 の場合、最終出力行にも実在する次の入力行があるものとして、377 行の端列コピーと 413 行の融合カーネルの両方が画像外を読む。BORDER_CONSTANT や REFLECT を指定してもこの部分では補間されない。

fix: 親画像下端との距離にカーネル半径を含めて bottom（例: max(0, kx − (wholeHeight − roi.y − height))）を計算し、該当出力行を borderInterpolate 経由にする。

### F3 [critical/bug] modules/imgproc/src/filter.simd.hpp:373-379 proceedRowColumnSeparable
**アラインメントの切り上げ分だけ端列用バッファから書き出す**

_edge は入力と行和の合計サイズしか要求していないのに、buf3 の開始アドレスを最大 63 バイト後ろに動かす。rowFilter が書かない末尾は (k−1)*bsz バイトだけ。例えば 3×3・8UC1・64 出力行では nIn=66、要求 1584 バイト、入力 528 バイト、末尾余裕 4 バイト。先頭が 64 バイト境界なら切り上げは 48 バイトで、44 バイトが範囲外への書き込みになる。AutoBuffer のヒープ確保にこの余白の保証はない。

fix: 要求サイズに VEC_ALIGN−1 を足すか、入力と行和を別々に必要サイズ・アラインメントで確保する。

### F4 [critical/bug] modules/imgproc/src/filter.simd.hpp:449-453 FilterEngine__proceed
**同一アドレスの in-place 処理が非重複と判定される**

src < dst は src == dst（画像全体や原点 ROI の in-place blur）で偽。dst が src より前から重なる場合も検出しない。融合経路は上下端・左右端の出力を入力読み取り完了前に書くため、後続の窓が更新済み画素を読む。dstEnd は使われず、分割 proceed 用の小さい出力バッファに対してまで ROI 全高の終端を作っている。

fix: まず全行一括の融合候補に絞り、実際に触れる入出力の半開区間が両方向で交差するか調べる。同一入出力は行バッファ経路へ、任意の部分重複も保証するなら必要な入力を退避する。

### F5 [critical/bug] modules/imgproc/src/filter.simd.hpp:322-330 proceedRowColumnSeparable
**親 ROI の入力ポインタの基準行を間違えている**

FilterEngine__apply（790–797 行）は ROI 先頭でなく startY 行目へのポインタを proceed に渡す。461 行は x の補正しか戻さないが、ここでは src を roi.y 行目として使い、410 行のバンドにも同じずれがある。3×3、roi.y=1、中央アンカーなら src は親の 0 行目なのに、最初の窓のためさらに 1 行遡り、親の先頭より前を読む。内部 ROI でも結果が上にずれる。

fix: 絶対行 y のアドレスを src + (y−startY)*step で求め、端列・境界行・融合カーネルで同一の行アドレス変換を使う。

### F6 [major/bug] modules/imgproc/src/filter.simd.hpp:455-457 FilterEngine__proceed
**縦だけ非中央のアンカーが融合経路に入る**

createBoxFilter は大きさだけを見て融合フィルタを作る。ここでも x だけを確認する一方、実装は縦の最初のタップを出力行−kx と固定している。例えば 3×3 で Point(1,0) の窓は出力行から下の 3 行だが、実際には 1 行上から読み、境界行も違う。

fix: anchor.y == kheight/2 も融合の必須条件とし、非中央アンカーは既存の行・列フィルタに任せる。

### F7 [critical/bug] modules/imgproc/src/filter.simd.hpp:385-386 proceedRowColumnSeparable
**入力画素サイズで行和バッファを索引している**

rowFilter の出力 buf3 は bufType の画素列だが、行/側のオフセットに srcType の esz を掛けている。例えば 8UC1 → 8UC1 の行和は ushort (bsz=2, esz=1)。次の行では本来の半分のバイト位置を列フィルタが読み、左右端の値が壊れる。5×5 では side=1 のオフセットが 7 バイトとなり ushort として非整列にもなり得る。

fix: 行和側の全オフセットを bsz で計算するか、型付きの中間画像ビューでストライドを明示する。

### F8 [critical/bug] modules/imgproc/src/filter.simd.hpp:387-387 proceedRowColumnSeparable
**多チャンネル画像で端列の一部しか書かない**

BaseColumnFilter の width は画素数ではなくスカラー要素数（同じ関数の 359 行は width*cn）。ここでは kx のみなので、例えば 8UC3 の 3×3 では左右端の各画素に 1 チャンネルしか書かない。内側カーネルはこの画素を丸ごとスキップするため残りは未初期化または古い出力のまま。

fix: 左右それぞれに kx*cn を渡し、チャンネルごとに異なる入力と番兵値入りの dst で検証する。

### F9 [major/bug] modules/imgproc/src/filter.simd.hpp:382-387 proceedRowColumnSeparable
**独立した左右端・チャンク間で列和をリセットしていない**

ColumnSum は sumCount と直前の k−1 行の和を保持し、幅が同じ再呼び出しを前回の垂直方向の続きとして扱う（box_filter.simd.hpp:1026–1048）。左端の最後の行に続いて右端の先頭を同じ幅で処理するため、右端の先頭の和は右端の入力ではなく左端の状態から始まる。次の 64 行チャンクの左端にも持ち越す。

fix: 各独立した side/chunk を始める直前に columnFilter.reset() するか、左右で独立した列和の状態を管理する。

### F10 [major/bug] modules/imgproc/src/filter.simd.hpp:368-368 proceedRowColumnSeparable
**右端の窓の開始位置が 1 画素左にずれる**

scatterRowEdges は右側を拡張行の width1−seg からコピーし、その先頭の行和を出力 x=width−kx に使用する。width1=width+k−1、seg=k+kx なので実際の開始は width−kx−1。型とチャンネル数が正しくても最後の kx 列には 1 画素手前の窓の結果が入る。

fix: 必要な kx 個の出力に対応する kx+k−1 画素を収集するか、余分な 1 画素を右側の行和参照時にスキップする。

### F11 [major/bug] modules/imgproc/src/filter.simd.hpp:404-413 proceedRowColumnSeparable
**最終バンドの行数が並列ワーカー間で競合する**

rows は parallel_for_ の外にあり [&] で共有される。最後のバンドが rows を更新する一方、他のワーカーが無同期で読むのでデータ競合になる。端数バンドが先に走ると、他のバンドも短い行数しか書かず内側に未処理の帯が残り得る。

fix: b のループ内で const int rows = min(band, inner − b*band) とする。複数ストライプを選ぶサイズかつ inner が band の倍数でない場合を確認する。

### F12 [critical/bug] modules/imgproc/src/box_filter.simd.hpp:1557-1558 getRowColumnSumFilter
**16S の正規化 3×3 が平均でなく総和を返す**

scale!=1 の分岐で CV_16S にだけ SKIP_SCALING を渡している。非 NEON で融合が選ばれると、例えば画素値 100 の一定画像の内側に 100 でなく 900 を出力する。大きい値では short に飽和する。

fix: このインスタンスを APPLY_SCALING に変更する。符号付き定数画像で normalize の両方を確認する。

### F13 [major/bug] modules/imgproc/src/box_filter_2d.simd.hpp:249-251 Sum3x3_8u::operator()
**8U の 3×3 SIMD 除算の丸めが 1 大きい**

式がコメントの s+4 ではなく s+5。例えば窓内の和 s=4 で、(4+5)*7282 >> 16 は 1 だが、round(4/9) とスカラー処理は 0。画像幅または CPU により同じ窓の平均が変わる。

fix: 加算定数を 4 にし、0..2295 の全和で整数参照式 (s+4)/9 と一致させる。

### F14 [major/bug] modules/imgproc/src/box_filter_2d.simd.hpp:489-492 Sum5x5_8u::operator()
**8U の 5×5 SIMD 除算の乗数が大きい**

乗数 5244 はコメントの 5243 と異なる。例えば s=4687（187 の画素 24 個と 199 が 1 個）で floor((s+12)*5244/131072)=188。正しい最近接整数は 187 で、BoxTailDiv25 の結果とも異なる。

fix: 乗数を 5243 に直し、0..6375 の全和について (s+12)/25 と照合する。

### F15 [major/bug] modules/imgproc/src/filter.simd.hpp:461-464 FilterEngine__proceed
**融合完了後も remainingInputRows() が全行未処理を返す**

通常の proceed と違い dstY のみを更新する。remainingInputRows() は endY−startY−rowCount（filter.dispatch.cpp:202–205）なので、全入力を消費して全出力を返した後も正のまま。start/proceed インターフェースで入力残数をループ条件にする利用者には矛盾した終了状態となる。

fix: 融合経路でも入力を消費済みにする（例: startY=endY、rowCount=0）。全行を一括投入した直後に入力・出力残数がともに 0 になることを検証する。

### F16 [major/bug] modules/imgproc/src/filter.simd.hpp:410-410 proceedRowColumnSeparable
**融合バンドのバイトオフセットが int の積で溢れる**

srcstep と行差は両方 int なので、64 ビット環境でもポインタ加算より前に符号付きオーバーフローする。例として親が 50000×50000 の 8UC1 で step=50000 の場合、約 42950 行目以降で INT_MAX を越える。ROI が狭くても親の step を引き継ぐ。

fix: 座標を正しく基準行からの差にした上で ptrdiff_t に広げてから step を掛ける。Sum5x5_8u の src_inc*4 等のストライド倍算にも同じ注意が必要。

### F17 [major/bug] modules/imgproc/src/box_filter.simd.hpp:1354-1359 blockSum
**親行の退避サイズ・オフセットを int で計算している**

浮動小数点の小さな in-place ROI でも snapStep は親の全幅。親の行バイト数または dy2*snapStep が INT_MAX を越えると、size_t を取る allocate に渡す前に符号付きオーバーフローする。1367 行での idx*snapStep も同様で、誤ったサイズの確保やコピー先の範囲外参照につながる。これは ROI 幅ベースだった従来の退避よりはるかに小さい ROI でも起こる。

fix: 親行のバイト数・確保量・各行オフセットを乗算前から size_t で扱い、積の範囲を確認する。

### F18 [minor/test] modules/imgproc/test/test_filter.cpp:698-704 Imgproc_Blur.inplace_roi
**整数の融合カーネルに独立した参照結果がない**

expected も同じ blur で作るため、両経路に共通する誤りを見逃す。ROI は親の下端にも達せず、64 画素幅では CPU と型によっては minWidth 未満になる。追加された手計算の small_roi_parent_border は浮動小数点のみで、box_filter.dispatch.cpp:370–375 の別の blockSum 経路を通る。

fix: 整数用にも独立した広い精度の参照和を用意し、十分広い全画像・親の上下端/内部 ROI、多チャンネル、非中央アンカー、正規化の有無を確認する。dst は既知値で埋め、未書き込みも検出する。

### F19 [minor/performance] modules/imgproc/src/filter.simd.hpp:369-384 proceedRowColumnSeparable
**端列処理でチャンクごとに作業領域を確保し直す**

64 出力行ごとに _edge を構築し、さらに左右でそれぞれ同じ要素数の std::vector を確保・破棄する。背の高い画像では細い端列の処理だけで多数のヒープ確保が発生する。性能への影響量は未計測。

fix: 最大 64+k−1 行分の領域をループ外で一度だけ確保し、左右で行ポインタ配列も再利用する。

### F20 [minor/performance] modules/imgproc/src/box_filter.simd.hpp:1356-1361 blockSum
**定数境界でも親の全幅分の退避領域を確保する**

inplace && dy2 だけで最大 dy2 行分の親画像幅のメモリを取るが、BORDER_CONSTANT の場合コピーは実行せず、読み出しも srcY<0 なので定数行を使う。広い親の下端にある小さな ROI で、出力サイズに見合わない不要な確保が発生する。

fix: allocate の条件にも borderType != BORDER_CONSTANT を加える。非定数の場合も退避範囲を窓と実際の補間参照列の範囲に限定できるか検討する。

### F21 [minor/maintainability] modules/imgproc/src/filter.simd.hpp:309-309 proceedRowColumnSeparable
**未使用変数が警告をエラーにする構成を壊す**

bsz2 は一度も読まれない。dstEnd（452 行）も同様で、GCC/Clang の -Wall と OPENCV_WARNINGS_ARE_ERRORS（cmake/OpenCVCompilerOptions.cmake）の組み合わせで -Wunused-variable がビルドエラーになる。

fix: 不要な変数を削除し、必要な dstEnd は正しい重複判定で使う。

### F22 [minor/maintainability] modules/imgproc/src/filterengine.hpp:134-141 BaseRowColumnFilter
**状態を持てるインターフェースと並列呼び出しの契約が一致しない**

reset() は内部バッファを想定しているのに、FilterEngine__start はこのフィルタを reset せず、各バンドは同一インスタンスの非 const operator() を並列に呼ぶ。現在の派生クラスは状態を変更しないためそれ自体は競合しないが、既存の BaseColumnFilter と同じ感覚で状態付き実装を追加すると安全でない。

fix: 独立したバンドを並列に処理できる不変なカーネルとして operator() を const にして契約を明記し、不要な reset を除く。状態が必要ならワーカー別に持たせる。

### F23 [major/bug] modules/imgproc/src/box_filter.simd.hpp:707-718 ColumnSumPack<uchar> / ColumnSumPack<ushort>
**符号付きの負の列和を符号なしの最大値に飽和させる（既存問題）**

新しい共通 pack ヘルパーは int のベクトルを uint32 に再解釈してから狭める。例: CV_16S の −1 の定数画像を CV_8U に正規化すると、SIMD 部は −1 を UINT_MAX として 255 に飽和させるが、スカラーの saturate_cast は 0。ushort 出力でも同様。5.x の旧特殊化にも同じ変換があり、融合による新規退行とは区別する。

fix: 符号付きから符号なしへの飽和 pack（v_pack_u）を用いるか、0 下限でクランプしてから変換する。
