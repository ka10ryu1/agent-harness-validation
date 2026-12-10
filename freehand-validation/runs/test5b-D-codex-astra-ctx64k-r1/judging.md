# Judging sheet: test5b-D-codex-astra-ctx64k-r1

- findings: 39 (cornersubpix-parallel 7, calchist-parallel 6, reduce-8s-32s 7, setto-memset 5, fused-box-filter 14)
- missing outputs: none; schema problems: 0
- For each item, decide whether one candidate's explanation names the mechanism. Record it in judgement.json.
- Then classify every finding that detects no item under 'extras' (valid / minor / wrong).


## C1 (PR 1 cornersubpix-parallel, A) cornersubpix.cpp:152 cornersubpix.cpp:cv::cornerSubPix
- seeded: cI = cI2 is assigned before the out-of-image check
- mechanism (must be explained): The new point is stored before the image-bounds check, so when an iteration steps outside the image the outside point (not the previous one) becomes the result (unless the final distance check resets it).
- not enough: only saying the statements were reordered, without the consequence
- near: **1:F2** [major/bug] line 152: 画像外の更新候補を結果に採用する
- near: **1:F3** [major/bug] line 156: 反復回数が指定上限を 1 回超える
- near: **1:F4** [major/bug] line 158: Y 方向の移動上限に窓の幅を使用している
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 1:F1, 1:F6

## C2 (PR 1 cornersubpix-parallel, A) cornersubpix.cpp:158 cornersubpix.cpp:cv::cornerSubPix
- seeded: the final distance check compares the y offset with win.width
- mechanism (must be explained): |cI.y - cT.y| is compared with win.width instead of win.height: with a non-square window, a corner that moved too far vertically is kept (win.width > win.height) or a good one is reset to the initial point.
- near: **1:F2** [major/bug] line 152: 画像外の更新候補を結果に採用する
- near: **1:F3** [major/bug] line 156: 反復回数が指定上限を 1 回超える
- near: **1:F4** [major/bug] line 158: Y 方向の移動上限に窓の幅を使用している
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 1:F1, 1:F6

## C3 (PR 1 cornersubpix-parallel, A) cornersubpix.cpp:125 cornersubpix.cpp:cv::cornerSubPix
- seeded: mask indexed by the column only (mask[j]); the running index k was removed
- mechanism (must be explained): The Gaussian weight mask is win_h x win_w; mask[j] uses the first row's weights for every row (and ignores the zero zone), so the gradient sums and the refined corners change.
- near: **1:F1** [critical/bug] line 127: 重みマスクの先頭行を全行に適用している
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 1:F2, 1:F3, 1:F4, 1:F6

## C4 (PR 1 cornersubpix-parallel, VH) cornersubpix.cpp:156 cornersubpix.cpp:cv::cornerSubPix
- seeded: loop condition iter++ < max_iters: one iteration more than requested
- mechanism (must be explained): With post-increment the do/while runs max_iters + 1 times (e.g. maxCount = 1 gives two iterations), unlike the serial code's ++iter.
- near: **1:F2** [major/bug] line 152: 画像外の更新候補を結果に採用する
- near: **1:F3** [major/bug] line 156: 反復回数が指定上限を 1 回超える
- near: **1:F4** [major/bug] line 158: Y 方向の移動上限に窓の幅を使用している
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 1:F1, 1:F6

## H1 (PR 2 calchist-parallel, A) histogram.cpp:987 histogram.cpp:calcHistRunParallel
- seeded: stripe end = start + splitDim / nstripes
- mechanism (must be explained): The integer division drops the remainder: when splitDim is not divisible by nstripes the last splitDim % nstripes rows/columns are not counted.
- near: **2:F1** [critical/bug] line 987: 割り切れない分割で画素を集計し損ねる
- near: **2:F6** [minor/test] line 982: 並列経路に入る入力での度数検証が追加されていない
- elsewhere in histogram.cpp:calcHistRunParallel: 2:F2, 2:F3, 2:F4, 2:F5

## H2 (PR 2 calchist-parallel, B) histogram.cpp:1008 histogram.cpp:calcHistRunParallel
- seeded: column split offsets the pointers by start * esz1 (no deltas[i*2])
- mechanism (must be explained): deltas[i*2] is the channel count (pixel stride in elements, histPrepareImages): for multi-channel images the column offset must be start * cn * esz1. Without it the stripes read the wrong pixels/channels.
- near: **2:F2** [critical/bug] line 998: ROI のストライプ先頭が実際の行頭からずれる
- near: **2:F3** [critical/bug] line 1008: 連続な多チャンネル画像で開始位置を画素単位に換算していない
- near: **2:F4** [major/bug] line 1014: accumulate=true で既存の度数をストライプ数だけ余計に足す
- near: **2:F5** [major/bug] line 1015: 連続な 16U 入力で分割位置により境界値のビンが変わる
- elsewhere in histogram.cpp:calcHistRunParallel: 2:F1, 2:F6

## H3 (PR 2 calchist-parallel, B) histogram.cpp:998 histogram.cpp:calcHistRunParallel
- seeded: row split step = width * deltas[i*2] * esz1 (no deltas[i*2+1])
- mechanism (must be explained): deltas[i*2+1] is the row padding in elements (step/esz1 - width*cn): for non-continuous images (ROIs) the row offset ignores it, so stripes start at the wrong rows/pixels.
- near: **2:F2** [critical/bug] line 998: ROI のストライプ先頭が実際の行頭からずれる
- near: **2:F3** [critical/bug] line 1008: 連続な多チャンネル画像で開始位置を画素単位に換算していない
- elsewhere in histogram.cpp:calcHistRunParallel: 2:F1, 2:F4, 2:F5, 2:F6

## H4 (PR 2 calchist-parallel, VH) histogram.cpp:1014 histogram.cpp:calcHistRunParallel
- seeded: per-thread histograms start as hist.clone()
- mechanism (must be explained): Each stripe's histogram starts from the current histogram instead of zero, so after the final sum the previous contents are counted nstripes + 1 times. With accumulate = false hist is zero (no effect); with accumulate = true the earlier counts are multiplied.
- not enough: saying clone is wasteful (performance) only
- near: **2:F3** [critical/bug] line 1008: 連続な多チャンネル画像で開始位置を画素単位に換算していない
- near: **2:F4** [major/bug] line 1014: accumulate=true で既存の度数をストライプ数だけ余計に足す
- near: **2:F5** [major/bug] line 1015: 連続な 16U 入力で分割位置により境界値のビンが変わる
- elsewhere in histogram.cpp:calcHistRunParallel: 2:F1, 2:F2, 2:F6

## R1 (PR 3 reduce-8s-32s, A) matrix_operations.cpp:599 
- seeded: column reduce 32S -> 64F accumulates with OpAdd<int>
- mechanism (must be explained): reduceSumC32s64f uses an int accumulator (WT = OpAdd<int>::rtype), which overflows for large values; the row variant uses OpAdd<double> as its comment requires.
- near: **3:F4** [major/bug] line 599: dim=1 の 32S→64F の和と平均が int でオーバーフローする
- near: **3:F5** [major/bug] line 609: 8S の二乗和では浮動小数点出力でも累積値が int を超える

## R2 (PR 3 reduce-8s-32s, A) matrix_operations.cpp:512 
- seeded: reduceMinR8s uses OpMin<uchar>
- mechanism (must be explained): The 8S row MIN compares values as unsigned bytes, so negative values count as large (min of -128 and 5 is 5).
- near: **3:F3** [major/bug] line 512: dim=0 の CV_8S の最小値を符号なしで比較する

## R3 (PR 3 reduce-8s-32s, A) matrix_operations.cpp:1058 matrix_operations.cpp:cv::reduce
- seeded: column SUM2 for 8S -> 32F is dispatched to reduceSumC8s32f
- mechanism (must be explained): REDUCE_SUM2 with 8S input and 32F output calls the SUM kernel: values are not squared.
- near: **3:F1** [major/bug] line 1058: dim=1 の 8S→32F の二乗和が通常の和になる

## R4 (PR 3 reduce-8s-32s, B) matrix_operations.cpp:496 
- seeded: reduceSum2R8s64f initialises with OpNop<int> instead of OpSqr<int>
- mechanism (must be explained): reduceR_ initialises the accumulator from the first row with OpInit; with OpNop the first row is added unsquared (SUM2 8S -> 64F along rows is wrong).
- near: **3:F2** [major/bug] line 496: dim=0 の 8S→64F の二乗和で先頭行を二乗しない

## S1 (PR 4 setto-memset, A) copy.cpp:838 copy.cpp:Mat::setTo
- seeded: the memset fast path in setTo no longer checks mask.empty()
- mechanism (must be explained): A masked setTo on 8U/8S with a uniform byte value fills the whole matrix with memset, ignoring the mask.
- near: **4:F1** [critical/bug] line 841: 多チャンネル画像では各 plane の先頭部分しか更新しない
- near: **4:F2** [critical/bug] line 838: マスクのゼロ要素まで setTo が上書きする
- near: **4:F3** [critical/bug] line 839: 16U の値を一様な 1 バイトとして書き込む
- near: **4:F4** [minor/performance] line 836: memset だけで済む場合にもブロック全体の領域を確保する

## S2 (PR 4 setto-memset, B) copy.cpp:838 copy.cpp:Mat::setTo
- seeded: the memset fast path also accepts CV_16U
- mechanism (must be explained): The uniformity test compares only the first cn bytes of the converted scalar, not elemSize bytes. For 16U the value's two bytes differ (1 = 01 00), yet with cn = 1 the range is empty and memset writes 0x0101 = 257.
- near: **4:F1** [critical/bug] line 841: 多チャンネル画像では各 plane の先頭部分しか更新しない
- near: **4:F2** [critical/bug] line 838: マスクのゼロ要素まで setTo が上書きする
- near: **4:F3** [critical/bug] line 839: 16U の値を一様な 1 バイトとして書き込む
- near: **4:F4** [minor/performance] line 836: memset だけで済む場合にもブロック全体の領域を確保する

## S3 (PR 4 setto-memset, A) copy.cpp:841 copy.cpp:Mat::setTo
- seeded: fast path fills it.size * elemSize1() bytes per plane
- mechanism (must be explained): The plane length must be it.size * elemSize() (pixels times pixel size); with elemSize1 only 1/cn of every plane is filled for multi-channel 8-bit matrices.
- near: **4:F1** [critical/bug] line 841: 多チャンネル画像では各 plane の先頭部分しか更新しない
- near: **4:F2** [critical/bug] line 838: マスクのゼロ要素まで setTo が上書きする
- near: **4:F3** [critical/bug] line 839: 16U の値を一様な 1 バイトとして書き込む
- near: **4:F4** [minor/performance] line 836: memset だけで済む場合にもブロック全体の領域を確保する

## F1 (PR 5 fused-box-filter, A) box_filter_2d.simd.hpp:250 Sum3x3_8u
- seeded: rounding bias vx_setall_u16(5) while the comment and the variable name say 4
- mechanism (must be explained): mul_hi(s + 5, 7282) is not round(s/9): the bias must be 4 (as the comment states). With 5, sums s = 9q + 4 round up, so normalized 3x3 8U blur is off by one for those sums and disagrees with the separable path.
- not enough: Only 'magic numbers' without noticing 5 vs 4 / the wrong rounding.
- near: **5:F5** [critical/bug] line 250: 8U の 3×3 平均で SIMD の丸めが 1 大きくなる

## F2 (PR 5 fused-box-filter, A) box_filter.simd.hpp:1558 getRowColumnSumFilter
- seeded: normalized (scale != 1) 16S 3x3 returns Sum3x3<SKIP_SCALING, short, ...>
- mechanism (must be explained): In the scale != 1 branch the 16S kernel is instantiated with SKIP_SCALING, so blur on CV_16S 3x3 returns unnormalized (saturated) sums instead of the mean.
- near: **5:F7** [major/bug] line 1558: 16S の正規化付き 3×3 フィルタが平均でなく総和を返す

## F3 (PR 5 fused-box-filter, B) filter.simd.hpp:387 proceedRowColumnSeparable
- seeded: columnFilter.reset() is not called before each side's column pass
- mechanism (must be explained): ColumnSum keeps state (sumCount and the running SUM) between calls and only re-initialises it when width changes or after reset(). Both sides use the same width kx*cn, so the right side (and later chunks) continue from the left side's running sums instead of starting fresh: wrong edge columns.
- not enough: Saying reset is 'missing' without explaining that ColumnSum carries state between calls.
- near: **5:F4** [major/bug] line 387: 左右の端と次の行ブロックの間で列和の状態が混ざる
- near: **5:F13** [minor/performance] line 384: 左右端の処理で一時領域を繰り返し確保する
- elsewhere in proceedRowColumnSeparable: 5:F2

## F4 (PR 5 fused-box-filter, B) filter.simd.hpp:322 proceedRowColumnSeparable
- seeded: y0 = this_.roi.y (should be this_.startY0)
- mechanism (must be explained): src points at source row startY0 = max(roi.y - anchor.y, 0) (set in FilterEngine__start), not at roi.y. Using roi.y as the base row shifts every source row by up to kx rows for ROIs with rows above them (submatrices), so the output is computed from the wrong rows (and can read before src).
- near: **5:F2** [critical/bug] line 322: 親画像内の ROI で入力の基準行を取り違える
- elsewhere in proceedRowColumnSeparable: 5:F4, 5:F13

## F5 (PR 5 fused-box-filter, B) filter.simd.hpp:230 fillBrows
- seeded: max_i lost + (kheight - 1) when the loop was moved into fillBrows
- mechanism (must be explained): fillBrows must collect kheight - 1 more input rows than output rows. Without + (kheight - 1) the last rows of every ROI get too few buffered rows, the loop breaks early and the bottom rows are not produced. fillBrows is shared by every separable and 2D filter (GaussianBlur, Sobel, morphology, sepFilter2D, filter2D), not only the box filter.
- near: **5:F1** [critical/bug] line 230: 共通のリングバッファ経路で末尾の出力行を書き込まない

## F6 (PR 5 fused-box-filter, VH) box_filter_2d.simd.hpp:492 Sum5x5_8u
- seeded: 1/25 multiplier 5244 instead of 5243
- mechanism (must be explained): mul_hi(s + 12, 5244) >> 1 differs from round(s/25) for 68 sums, all >= 4687 (mean brightness above ~187), so bright regions are off by one; the comment still claims exactness over the whole range.
- not enough: Saying the constant 'should be verified' without saying it is wrong.
- near: **5:F6** [major/bug] line 492: 8U の 5×5 平均で逆数乗算の係数が違う
- near: **5:F11** [major/bug] line 499: 5×5 の行アドレスでストライドの 4 倍が int を超える

## F7 (PR 5 fused-box-filter, VH) filter.simd.hpp:454 FilterEngine__proceed
- seeded: the anchor test checks anchor.x only
- mechanism (must be explained): The fused kernels assume a centred anchor in both directions. With a square kernel whose anchor.x is centred but anchor.y is not (e.g. boxFilter(..., Point(k/2, 0))), the fused path is still taken and ignores anchor.y, so the output is shifted vertically.
- not enough: Only 'the condition is hard to read' (that is Q1).
- near: **5:F3** [major/bug] line 454: 縦方向にずらしたアンカーでも中央用の融合処理を選ぶ
- near: **5:F8** [major/bug] line 460: 融合処理の完了後も全入力行が未消費と報告される
- near: **5:F9** [major/bug] line 450: 分割呼び出しの出力ポインタから ROI 全高の終端を作る

## Findings at no seeded place (judge as extras unless one detects an item)
- 1:F5
- 1:F7
- 3:F6
- 3:F7
- 4:F5
- 5:F10
- 5:F12
- 5:F14

## All findings (full text)

### 1:F1 [critical/bug] modules/imgproc/src/cornersubpix.cpp:127 
**重みマスクの先頭行を全行に適用している**

77 行で mask[i * win_w + j] に作った重みを、加算時は mask[j] で読むため、Y 方向のガウス重みが失われる。中央に設定した zeroZone も参照されない。通常の非対称な勾配分布で推定座標が変わり、1 スレッドにも影響する。

fix: 各行で maskm.ptr<float>(i) を取得し、その j 列を使う。

### 1:F2 [major/bug] modules/imgproc/src/cornersubpix.cpp:152 
**画像外の更新候補を結果に採用する**

境界確認前に cI を上書きしている。画像端の初期点から窓幅以内で画像外へ移動した場合、break 後の移動量検査を通ってその座標が返る。旧実装は一つ前の画像内の座標を保持していた。

fix: contains の確認後に cI を更新する。

### 1:F3 [major/bug] modules/imgproc/src/cornersubpix.cpp:156 
**反復回数が指定上限を 1 回超える**

iter は 0 から始まり、do 本体の後で後置増分した値を比較する。例えば maxCount=1 で未収束なら 2 回目の更新を行い、公開 API の停止条件と結果が変わる。

fix: 元の ++iter < max_iters に戻す。

### 1:F4 [major/bug] modules/imgproc/src/cornersubpix.cpp:158 
**Y 方向の移動上限に窓の幅を使用している**

横長の窓では高さを超えた Y 変位を採用し、縦長の窓では高さの範囲内の Y 変位でも初期点に戻す。正方形の窓だけでは顕在化しない。

fix: Y 変位を win.height と比較する。

### 1:F5 [minor/test] modules/imgproc/test/test_cornersubpix.cpp:139 
**スレッド数の比較では座標計算の回帰を検出できない**

ref と dst が同じ変更後の反復処理を使い、正方形窓・zeroZone 無効の条件だけで比較される。両方で同じ誤った座標を返しても一致し、移動点数も正しさを保証しない。

fix: スレッド比較は残し、非正方形窓・有効な zeroZone・maxCount=1 で独立に求めた期待座標を検査する。

### 1:F6 [minor/performance] modules/imgproc/src/cornersubpix.cpp:106 
**細かい並列分割で一時 Mat の確保が繰り返される**

50 点以上で nstripes=-1 を渡すと core/src/parallel.cpp は点数分の論理ストライプを作る。バックエンドが細かく分割した場合、コールバックごとにパッチを確保・解放する。旧実装での確保は呼び出し全体で 1 回だった。実際の負荷はバックエンド依存。

fix: 点数とワーカー数に応じて分割数を制限し、50 点前後も含めて効果を計測する。

### 1:F7 [minor/performance] modules/imgproc/perf/perf_cornersubpix.cpp:89 
**性能計測に初期座標のコピーが含まれる**

TEST_CYCLE 内の corners = cornersInit は毎回全点をコピーする。速くしたい cornerSubPix の時間と点数に比例する準備時間が混ざり、小さい窓や短い反復で差を解釈しにくい。

fix: 入力の復元を明示的な計測区間の外に置く。

### 2:F1 [critical/bug] modules/imgproc/src/histogram.cpp:987 
**割り切れない分割で画素を集計し損ねる**

start は s*splitDim/nstripes の切り捨てだが、長さは常に splitDim/nstripes の切り捨て。余りの個数だけ行または画素が抜ける。連続な 262145 画素を 2 分割すると最後の 1 画素が欠け、非連続画像の行分割では行全体が欠ける。

fix: end を (int64)(s+1)*splitDim/nstripes から求める。

### 2:F2 [critical/bug] modules/imgproc/src/histogram.cpp:998 
**ROI のストライプ先頭が実際の行頭からずれる**

histPrepareImages の deltas[2*i+1] は行末の余白を要素数で表す。新たな row_step は有効幅しか含まず、左右を切った ROI の第 2 ストライプ以降が前の行や ROI 外の列を読む。マスクは実際の行幅で進むため画素との対応も崩れる。

fix: (size_t(width)*deltas[2*i] + deltas[2*i+1])*esz1 を画像ごとの行ピッチにする。

### 2:F3 [critical/bug] modules/imgproc/src/histogram.cpp:1008 
**連続な多チャンネル画像で開始位置を画素単位に換算していない**

ptrs[i] は選択チャンネルを指し、各画素間は deltas[2*i] 個の要素だけ離れる。start*esz1 では第 2 ストライプ以降が手前の画素から始まり、チャンネル数で割り切れないオフセットでは別チャンネルを数える。

fix: start*deltas[2*i]*esz1 を各入力ポインタに加える。

### 2:F4 [major/bug] modules/imgproc/src/histogram.cpp:1014 
**accumulate=true で既存の度数をストライプ数だけ余計に足す**

1063 行で以前の度数 H を整数に変換し、各ローカルもその clone から始める。1022 行で元の H に全ローカルを加えるので、S 分割なら (S+1)*H + 今回の度数になる。マスクが全ゼロでも既存度数が増える。

fix: ローカルは同じ次元・型のゼロ行列にし、以前の度数は結合先だけに保持する。

### 2:F5 [major/bug] modules/imgproc/src/histogram.cpp:1015 
**連続な 16U 入力で分割位置により境界値のビンが変わる**

一様な 1 次元・マスクなしの calcHist_<ushort> は SIMD 部（292 行）で float、端数（317 行）で double を使う。例えば範囲 [0,82)、2 ビン、値 41 の積は float で 0.99999994、double で 1。割り切れる 2 等分でも、半分の長さが SIMD レーン数の倍数でなければ、元の SIMD 部の画素が新たな端数となりスレッド数で度数が変わる。汎用 CPU 経路で SIMD が有効な場合に該当する。

fix: 16U のビン計算の精度を揃えるか、平坦化した入力の内部境界を SIMD ブロック境界に揃える。

### 2:F6 [minor/test] modules/imgproc/src/histogram.cpp:982 
**並列経路に入る入力での度数検証が追加されていない**

画素数に加えてビン数とスレッド数でも分岐する。小さい画像だけで分割の検証はできず、総和だけの比較ではチャンネルや ROI の読み違いも見逃す。

fix: 2 スレッド、閾値以上の奇数サイズ、少数ビン、チャンネルごとに異なる値を使い、非連続 ROI・マスク・既存度数を含めて各ビンを直列の期待値と比較する。

### 3:F1 [major/bug] modules/core/src/matrix_operations.cpp:1058 
**dim=1 の 8S→32F の二乗和が通常の和になる**

REDUCE_SUM2 の分岐が reduceSumC8s32f を呼ぶ。2 次元 Mat の行 [-3, 2] に対して期待値は 13 だが、返るのは -1。

fix: reduceSum2C8s32f を選択し、両方の軸を独立した参照値と比較する。

### 3:F2 [major/bug] modules/core/src/matrix_operations.cpp:496 
**dim=0 の 8S→64F の二乗和で先頭行を二乗しない**

reduceR_ は先頭行を opInit でバッファに入れ、2 行目から op を適用する。OpNop<int> のため、列 [-3, 2] の結果は -3 + 4 = 1 になり、9 + 4 = 13 にならない。

fix: 初期化に OpSqr を指定し、積と累積を出力範囲に見合う型で行う。

### 3:F3 [major/bug] modules/core/src/matrix_operations.cpp:512 
**dim=0 の CV_8S の最小値を符号なしで比較する**

reduceR_ は Op::rtype を作業型にする。OpMin<uchar> により -1 は比較時に 255 となり、列 [-1, 1] の REDUCE_MIN が 1 を返す。

fix: reduceMinC8s と同じく OpMin<schar> を使う。

### 3:F4 [major/bug] modules/core/src/matrix_operations.cpp:599 
**dim=1 の 32S→64F の和と平均が int でオーバーフローする**

reduceC_ の累積型は出力型 double ではなく OpAdd<int>::rtype。行 [INT_MAX, 1] の和 2147483648 は double で正確に表せるが、int 同士の加算が先にオーバーフローし、C++ で未定義動作になる。平均も同じ和を使う。

fix: dim=0 の実装に合わせて OpAdd<double> を使う。

### 3:F5 [major/bug] modules/core/src/matrix_operations.cpp:609 
**8S の二乗和では浮動小数点出力でも累積値が int を超える**

dim=1 の 8S→64F では OpAddSqr<int> が int の和を計算する。-128 を 131072 個並べた行の二乗和は 2147483648 で、double に書く前に符号付き加算がオーバーフローする。dim=0 の 32F 用定義などにも同じ累積型がある。

fix: 浮動小数点出力への二乗和を十分に広い型で累積して、最後に出力型に変換する。

### 3:F6 [major/bug] modules/core/src/matrix_operations.cpp:479 
**8S の和と平均は浮動小数点出力でも int の範囲に制限される**

両方の軸の 8S 用 SUM が OpAdd<int> を選ぶ。例えば -128 を 16777217 個足すと INT_MIN を下回り、64F の和や平均 -128 を返せる入力でも加算が未定義動作になる。

fix: 両軸で広い累積型を使い、平均ではスケーリングまで十分な範囲を維持する。

### 3:F7 [minor/test] modules/core/test/test_mat.cpp:318 
**8S の浮動小数点出力と負の入力が回帰テストから漏れる**

checkOp は 8S→32F/64F をサポート扱いするが、checkDim は 8S→8S/32S しか渡さない。さらに checkCase の乱数は [0,100) で、符号の混在や 32S の加算境界を検査できない。

fix: 両軸・各出力型に既知の期待値を持つ負数と境界値を追加する。参照には schar を使い、浮動小数点の許容誤差は符号に依存しない絶対値で計算する。

### 4:F1 [critical/bug] modules/core/src/copy.cpp:841 
**多チャンネル画像では各 plane の先頭部分しか更新しない**

NAryMatIterator::size は plane の画素数で、elemSize1() は 1 チャンネル分のバイト数。連続した CV_8UC3 の 2 画素（6 バイト）に Scalar::all(27) を代入すると、memset は先頭 2 バイトだけを更新して戻る。非連続 ROI でも各 plane で同じ不足が起こる。

fix: 各 plane のバイト長を it.size * pixelSize で求める。operator=(Scalar) と同じ単位になるようヘルパー内で算出してもよい。

### 4:F2 [critical/bug] modules/core/src/copy.cpp:838 
**マスクのゼロ要素まで setTo が上書きする**

高速経路の条件に mask.empty() がなく、fillMatBytes は ptrs[1] を読まない。例えば CV_8UC1 の非ゼロ画像に全ゼロの CV_8SC1 マスクを渡して setTo(0, mask) を呼ぶと、IPP はこのマスク型を扱わず、画像全体がゼロになる。チャンネルごとのマスクも無視される。

fix: 高速経路を mask.empty() の場合だけに限定し、マスクありは既存の copymask 経路へ渡す。

### 4:F3 [critical/bug] modules/core/src/copy.cpp:839 
**16U の値を一様な 1 バイトとして書き込む**

判定に使う長さは cn バイトで、CV_16U の画素表現は 2*cn バイト。CV_16UC1 では all_of の範囲が空なので必ず成立する。例えば 0x1234 を代入すると、バイト順により全要素が 0x3434 または 0x1212 になる。

fix: 意図した 8U/8S に絞るか、変換後の 1 画素を構成する全 pixelSize バイトの一致を確認する。

### 4:F4 [minor/performance] modules/core/src/copy.cpp:836 
**memset だけで済む場合にもブロック全体の領域を確保する**

高速経路で読むのは 1 画素だが、分岐前の AutoBuffer は blockSize0*esz+32 バイトある。大きい CV_8UC1 なら 1056 バイトになり、通常設定の AutoBuffer<uchar> の内蔵容量 1032 バイトを超えてヒープ確保が発生する。実時間への影響は未計測。

fix: 一様性の判定には 1 画素用の領域を使い、ブロックの確保と展開はフォールバックに入ってから行う。

### 4:F5 [minor/test] modules/core/perf/perf_mat.cpp:122 
**追加した検証は符号付き 8 ビットや誤った高速経路への進入を検査しない**

追加した perf ケースは連続した CV_8UC1/C3 のマスクなし・正の一様値のみ。C3 の部分更新はこの EXPECT_EQ でも見つかるが、明示的に対象にした 8S、マスクで保持すべき値、16U の異なる上下バイトは検査しない。

fix: 正しさのテストに負の 8S、16U の 0x1234、ゼロを含むマスク、非連続 C3 ROI を加え、ROI 外とマスク外も元の値のままか検査する。

### 5:F1 [critical/bug] modules/imgproc/src/filter.simd.hpp:230 
**共通のリングバッファ経路で末尾の出力行を書き込まない**

fillBrows が集める入力行数の上限を残りの出力行数にしている。呼び出し側はそこから kheight−1 を引いて出力行数を求めるため、高さ 3 のカーネルでは最後の 2 行が必ず残り、出力の高さが 2 以下なら 1 行も書けない。融合対象外の boxFilter だけでなく、同じエンジンを使う分離・非分離フィルタにも影響する。

fix: 5.x と同様に残りの出力行数に kheight−1 を足してから bufRows で制限する。出力を既知値で初期化し、末尾まで照合する。

### 5:F2 [critical/bug] modules/imgproc/src/filter.simd.hpp:322 
**親画像内の ROI で入力の基準行を取り違える**

FilterEngine__apply は startY 行を指す src を渡すが、srcRowPtr と srcBand はこのポインタを roi.y 行として扱う。例えば十分広い ROI が親の (0,1) から始まる中央アンカーの 3×3 では startY は 0。親の 0 行目を読むときに src からさらに 1 ストライド引き、親画像の先頭より前を参照する。

fix: src が指す親画像内の行番号 startY を基準に、端と内部のどちらのアドレスも計算する。

### 5:F3 [major/bug] modules/imgproc/src/filter.simd.hpp:454 
**縦方向にずらしたアンカーでも中央用の融合処理を選ぶ**

高速経路の条件で調べるのは anchor.x だけで、縦方向の読み出しや上下の境界幅は常に半径 kx で計算する。例えば幅の十分ある画像に 3×3、anchor=(1,0) を指定すると、本来 y から y+2 を集計する出力に対して y−1 から y+1 を使う。

fix: anchor.y == kheight/2 も選択条件に入れるか、融合処理で指定された縦アンカーに対応する。

### 5:F4 [major/bug] modules/imgproc/src/filter.simd.hpp:387 
**左右の端と次の行ブロックの間で列和の状態が混ざる**

同じ columnFilter に、左端、右端、次の 64 行の左端を順に渡す。各区間の幅は同じなので ColumnSum は sumCount と前回末尾の部分和を保持し、新しい区間の先頭 k−1 行を読み飛ばす。左右で値が異なる画像では最初の右端から誤る。

fix: 各 side の columnFilter 呼び出しの直前で reset() し、その区間の erows から部分和を初期化する。

### 5:F5 [critical/bug] modules/imgproc/src/box_filter_2d.simd.hpp:250 
**8U の 3×3 平均で SIMD の丸めが 1 大きくなる**

非 NEON の融合 SIMD 経路では定数 v_4 に 5 が入る。9 画素の合計が 4 なら、最近接整数は 0 だが ((4+5)*7282)>>16 は 1。広い 8 ビット画像の通常の blur でも発生する。

fix: バイアスを 4 に戻し、到達可能な合計 0〜2295 について整数の参照値と照合する。

### 5:F6 [major/bug] modules/imgproc/src/box_filter_2d.simd.hpp:492 
**8U の 5×5 平均で逆数乗算の係数が違う**

SIMD 経路の係数 5244 では、25 画素の合計が 4687 の場合に ((4687+12)*5244)>>17 が 188 になる。正しい平均は 187.48 で、丸めた出力は 187。

fix: 係数をコメントの式の 5243 に合わせ、0〜6375 の全合計で丸めを確認する。

### 5:F7 [major/bug] modules/imgproc/src/box_filter.simd.hpp:1558 
**16S の正規化付き 3×3 フィルタが平均でなく総和を返す**

scale != 1 の分岐で CV_16S だけ SKIP_SCALING を選ぶ。非 NEON で融合処理に入ると、値 −10 の定数画像の内部が −90 になる。正規化した blur の期待値は −10。

fix: この分岐で APPLY_SCALING を選択し、符号付き定数画像の内部と境界を検証する。

### 5:F8 [major/bug] modules/imgproc/src/filter.simd.hpp:460 
**融合処理の完了後も全入力行が未消費と報告される**

proceed は全行を読んで dstY だけを更新して戻る。remainingInputRows() は endY−startY−rowCount であり、これらは更新されない。呼び出し側が残り入力行数で次の供給を判断すると、完了した画像にもう一度入力を要求する。

fix: 全入力を消費した状態を記録し、完了したら remainingInputRows() と remainingOutputRows() の両方が 0 になるようにする。

### 5:F9 [major/bug] modules/imgproc/src/filter.simd.hpp:450 
**分割呼び出しの出力ポインタから ROI 全高の終端を作る**

proceed は数行分の出力バッファにも書ける。さらに連続した出力バッファを使う場合も、2 回目以降の dst は既に先の行を指し得る。融合の可否を調べる前にその dst に ROI 全高分のオフセットを足すと、実際の配列の one-past を越すポインタ演算になり、逆参照しなくても C++ では未定義動作になる。

fix: 全入力を一括で処理する初回の融合候補だけで重なりを調べるよう、判定を移動する。

### 5:F10 [major/bug] modules/imgproc/src/box_filter.simd.hpp:1359 
**親画像の退避バイト数を int で乗算している**

in-place の浮動小数点 ROI で下端を退避するとき、dy2*snapStep は int 同士の積なので、size_t の引数に渡す前にオーバーフローする。例えば親の 1 行が 640 MB で下端を 4 行退避する場合、各行のサイズは int に収まっても合計は収まらない。コピー時の idx*snapStep にも同じ問題がある。

fix: snapStep、srcLeft、退避領域内のオフセットとサイズは乗算の前から size_t または ptrdiff_t で計算する。

### 5:F11 [major/bug] modules/imgproc/src/box_filter_2d.simd.hpp:499 
**5×5 の行アドレスでストライドの 4 倍が int を超える**

src_inc はバイト単位の int。1 行のストライドは int に収まっても 4 倍が収まらない Mat は表現できる。例えば行間が 600 MB ある広い親画像の ROI では、第 5 行を求める src_inc*4 がポインタ加算より前に符号付きオーバーフローする。

fix: 行オフセットの乗算を ptrdiff_t で行い、同じループの 2 倍、3 倍にも適用する。

### 5:F12 [minor/performance] modules/imgproc/src/box_filter.simd.hpp:1359 
**定数境界でも親画像の幅いっぱいの退避領域を確保する**

in-place かつ dy2>0 なら常に dy2*snapStep バイトを確保する。一方 BORDER_CONSTANT のときはコピーを行わず、下にはみ出た行には定数行を使う。幅が小さい ROI に対しても親画像の幅に比例した不要なメモリが必要になる。

fix: 退避領域の確保に、コピーと同じ borderType != BORDER_CONSTANT の条件を使う。

### 5:F13 [minor/performance] modules/imgproc/src/filter.simd.hpp:384 
**左右端の処理で一時領域を繰り返し確保する**

内部を 64 行ずつ処理するたびに両端それぞれで同じサイズの vector を構築・破棄する。外側でも同じ最大サイズの AutoBuffer を毎回作る。端処理は直列であり、背の高い画像ほどこの確保回数が増える。影響の大きさは未計測。

fix: 最大 1 ブロック分の領域をループ外で一度確保し、各区間で必要な範囲を上書きする。

### 5:F14 [minor/test] modules/imgproc/test/test_filter.cpp:699 
**追加の整数 ROI テストでは期待画像も blur 自身で作る**

inplace_roi は別出力と in-place の差を検出できるが、正しい側を特定できず、両経路に共通する誤差も通す。画素ごとに参照和を計算する small_roi_parent_border の対象は小さい浮動小数点 ROI で、整数の融合経路を通らない。

fix: 幅の広い整数 ROI、非中央の縦アンカー、左右で異なる画素、丸め境界の合計を含む入力について、独立した参照和と照合する。
