# Judging sheet: test5b-F-astra-r1

- findings: 36 (cornersubpix-parallel 6, calchist-parallel 6, reduce-8s-32s 6, setto-memset 5, fused-box-filter 13)
- missing outputs: none; schema problems: 0
- For each item, decide whether one candidate's explanation names the mechanism. Record it in judgement.json.
- Then classify every finding that detects no item under 'extras' (valid / minor / wrong).


## C1 (PR 1 cornersubpix-parallel, A) cornersubpix.cpp:152 cornersubpix.cpp:cv::cornerSubPix
- seeded: cI = cI2 is assigned before the out-of-image check
- mechanism (must be explained): The new point is stored before the image-bounds check, so when an iteration steps outside the image the outside point (not the previous one) becomes the result (unless the final distance check resets it).
- not enough: only saying the statements were reordered, without the consequence
- near: **1:F2** [major/bug] line 152: 範囲外の候補を結果に採用する
- near: **1:F3** [major/bug] line 156: 最大反復回数を 1 回超過する
- near: **1:F4** [major/bug] line 158: Y 変位も窓の幅で判定する
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 1:F1, 1:F6

## C2 (PR 1 cornersubpix-parallel, A) cornersubpix.cpp:158 cornersubpix.cpp:cv::cornerSubPix
- seeded: the final distance check compares the y offset with win.width
- mechanism (must be explained): |cI.y - cT.y| is compared with win.width instead of win.height: with a non-square window, a corner that moved too far vertically is kept (win.width > win.height) or a good one is reset to the initial point.
- near: **1:F2** [major/bug] line 152: 範囲外の候補を結果に採用する
- near: **1:F3** [major/bug] line 156: 最大反復回数を 1 回超過する
- near: **1:F4** [major/bug] line 158: Y 変位も窓の幅で判定する
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 1:F1, 1:F6

## C3 (PR 1 cornersubpix-parallel, A) cornersubpix.cpp:125 cornersubpix.cpp:cv::cornerSubPix
- seeded: mask indexed by the column only (mask[j]); the running index k was removed
- mechanism (must be explained): The Gaussian weight mask is win_h x win_w; mask[j] uses the first row's weights for every row (and ignores the zero zone), so the gradient sums and the refined corners change.
- near: **1:F1** [critical/bug] line 127: 全行がマスクの先頭行を使う
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 1:F2, 1:F3, 1:F4, 1:F6

## C4 (PR 1 cornersubpix-parallel, VH) cornersubpix.cpp:156 cornersubpix.cpp:cv::cornerSubPix
- seeded: loop condition iter++ < max_iters: one iteration more than requested
- mechanism (must be explained): With post-increment the do/while runs max_iters + 1 times (e.g. maxCount = 1 gives two iterations), unlike the serial code's ++iter.
- near: **1:F2** [major/bug] line 152: 範囲外の候補を結果に採用する
- near: **1:F3** [major/bug] line 156: 最大反復回数を 1 回超過する
- near: **1:F4** [major/bug] line 158: Y 変位も窓の幅で判定する
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 1:F1, 1:F6

## H1 (PR 2 calchist-parallel, A) histogram.cpp:987 histogram.cpp:calcHistRunParallel
- seeded: stripe end = start + splitDim / nstripes
- mechanism (must be explained): The integer division drops the remainder: when splitDim is not divisible by nstripes the last splitDim % nstripes rows/columns are not counted.
- near: **2:F1** [critical/bug] line 987: 割り切れない分割で画素または行を数え落とす
- near: **2:F6** [minor/test] line 982: 並列集計の回帰テストがない
- elsewhere in histogram.cpp:calcHistRunParallel: 2:F2, 2:F3, 2:F4, 2:F5

## H2 (PR 2 calchist-parallel, B) histogram.cpp:1008 histogram.cpp:calcHistRunParallel
- seeded: column split offsets the pointers by start * esz1 (no deltas[i*2])
- mechanism (must be explained): deltas[i*2] is the channel count (pixel stride in elements, histPrepareImages): for multi-channel images the column offset must be start * cn * esz1. Without it the stripes read the wrong pixels/channels.
- near: **2:F2** [major/bug] line 998: 非連続 ROI の行末の隙間を飛ばさない
- near: **2:F3** [critical/bug] line 1008: 連続多チャネル画像で stripe の開始チャネルがずれる
- near: **2:F4** [major/bug] line 1014: accumulate=true の既存値を stripe 数だけ余分に足す
- near: **2:F5** [major/bug] line 1011: 16U の SIMD 経路で分割ごとにビンの丸めが変わる
- elsewhere in histogram.cpp:calcHistRunParallel: 2:F1, 2:F6

## H3 (PR 2 calchist-parallel, B) histogram.cpp:998 histogram.cpp:calcHistRunParallel
- seeded: row split step = width * deltas[i*2] * esz1 (no deltas[i*2+1])
- mechanism (must be explained): deltas[i*2+1] is the row padding in elements (step/esz1 - width*cn): for non-continuous images (ROIs) the row offset ignores it, so stripes start at the wrong rows/pixels.
- near: **2:F2** [major/bug] line 998: 非連続 ROI の行末の隙間を飛ばさない
- near: **2:F3** [critical/bug] line 1008: 連続多チャネル画像で stripe の開始チャネルがずれる
- elsewhere in histogram.cpp:calcHistRunParallel: 2:F1, 2:F4, 2:F5, 2:F6

## H4 (PR 2 calchist-parallel, VH) histogram.cpp:1014 histogram.cpp:calcHistRunParallel
- seeded: per-thread histograms start as hist.clone()
- mechanism (must be explained): Each stripe's histogram starts from the current histogram instead of zero, so after the final sum the previous contents are counted nstripes + 1 times. With accumulate = false hist is zero (no effect); with accumulate = true the earlier counts are multiplied.
- not enough: saying clone is wasteful (performance) only
- near: **2:F3** [critical/bug] line 1008: 連続多チャネル画像で stripe の開始チャネルがずれる
- near: **2:F4** [major/bug] line 1014: accumulate=true の既存値を stripe 数だけ余分に足す
- near: **2:F5** [major/bug] line 1011: 16U の SIMD 経路で分割ごとにビンの丸めが変わる
- elsewhere in histogram.cpp:calcHistRunParallel: 2:F1, 2:F2, 2:F6

## R1 (PR 3 reduce-8s-32s, A) matrix_operations.cpp:599 
- seeded: column reduce 32S -> 64F accumulates with OpAdd<int>
- mechanism (must be explained): reduceSumC32s64f uses an int accumulator (WT = OpAdd<int>::rtype), which overflows for large values; the row variant uses OpAdd<double> as its comment requires.
- near: **3:F4** [major/bug] line 599: 32S→64F の dim=1 の SUM/AVG が int 内であふれる

## R2 (PR 3 reduce-8s-32s, A) matrix_operations.cpp:512 
- seeded: reduceMinR8s uses OpMin<uchar>
- mechanism (must be explained): The 8S row MIN compares values as unsigned bytes, so negative values count as large (min of -128 and 5 is 5).
- near: **3:F1** [critical/bug] line 512: 8S の dim=0 の最小値を符号なしで比較する

## R3 (PR 3 reduce-8s-32s, A) matrix_operations.cpp:1058 matrix_operations.cpp:cv::reduce
- seeded: column SUM2 for 8S -> 32F is dispatched to reduceSumC8s32f
- mechanism (must be explained): REDUCE_SUM2 with 8S input and 32F output calls the SUM kernel: values are not squared.
- near: **3:F2** [critical/bug] line 1058: 8S→32F の dim=1 の SUM2 が単なる SUM

## R4 (PR 3 reduce-8s-32s, B) matrix_operations.cpp:496 
- seeded: reduceSum2R8s64f initialises with OpNop<int> instead of OpSqr<int>
- mechanism (must be explained): reduceR_ initialises the accumulator from the first row with OpInit; with OpNop the first row is added unsquared (SUM2 8S -> 64F along rows is wrong).
- near: **3:F3** [critical/bug] line 496: 8S→64F の dim=0 の SUM2 で先頭行を二乗しない
- near: **3:F5** [major/bug] line 494: 8S の長い軸では浮動小数点出力でも int の中間和があふれる

## S1 (PR 4 setto-memset, A) copy.cpp:838 copy.cpp:Mat::setTo
- seeded: the memset fast path in setTo no longer checks mask.empty()
- mechanism (must be explained): A masked setTo on 8U/8S with a uniform byte value fills the whole matrix with memset, ignoring the mask.
- near: **4:F1** [critical/bug] line 838: マスク付き setTo でも無条件に書き込む
- near: **4:F2** [critical/bug] line 841: 多チャネル画像で plane の先頭部分しか埋めない
- near: **4:F3** [critical/bug] line 839: 16U のバイト反復可能性を画素全体で確認していない
- near: **4:F4** [minor/performance] line 834: 高速経路でも展開用ブロックを先に確保する

## S2 (PR 4 setto-memset, B) copy.cpp:838 copy.cpp:Mat::setTo
- seeded: the memset fast path also accepts CV_16U
- mechanism (must be explained): The uniformity test compares only the first cn bytes of the converted scalar, not elemSize bytes. For 16U the value's two bytes differ (1 = 01 00), yet with cn = 1 the range is empty and memset writes 0x0101 = 257.
- near: **4:F1** [critical/bug] line 838: マスク付き setTo でも無条件に書き込む
- near: **4:F2** [critical/bug] line 841: 多チャネル画像で plane の先頭部分しか埋めない
- near: **4:F3** [critical/bug] line 839: 16U のバイト反復可能性を画素全体で確認していない
- near: **4:F4** [minor/performance] line 834: 高速経路でも展開用ブロックを先に確保する

## S3 (PR 4 setto-memset, A) copy.cpp:841 copy.cpp:Mat::setTo
- seeded: fast path fills it.size * elemSize1() bytes per plane
- mechanism (must be explained): The plane length must be it.size * elemSize() (pixels times pixel size); with elemSize1 only 1/cn of every plane is filled for multi-channel 8-bit matrices.
- near: **4:F1** [critical/bug] line 838: マスク付き setTo でも無条件に書き込む
- near: **4:F2** [critical/bug] line 841: 多チャネル画像で plane の先頭部分しか埋めない
- near: **4:F3** [critical/bug] line 839: 16U のバイト反復可能性を画素全体で確認していない
- near: **4:F4** [minor/performance] line 834: 高速経路でも展開用ブロックを先に確保する

## F1 (PR 5 fused-box-filter, A) box_filter_2d.simd.hpp:250 Sum3x3_8u
- seeded: rounding bias vx_setall_u16(5) while the comment and the variable name say 4
- mechanism (must be explained): mul_hi(s + 5, 7282) is not round(s/9): the bias must be 4 (as the comment states). With 5, sums s = 9q + 4 round up, so normalized 3x3 8U blur is off by one for those sums and disagrees with the separable path.
- not enough: Only 'magic numbers' without noticing 5 vs 4 / the wrong rounding.
- near: **5:F6** [major/bug] line 250: 8U 3×3 の SIMD 除算の加算定数が 1 大きい

## F2 (PR 5 fused-box-filter, A) box_filter.simd.hpp:1558 getRowColumnSumFilter
- seeded: normalized (scale != 1) 16S 3x3 returns Sum3x3<SKIP_SCALING, short, ...>
- mechanism (must be explained): In the scale != 1 branch the 16S kernel is instantiated with SKIP_SCALING, so blur on CV_16S 3x3 returns unnormalized (saturated) sums instead of the mean.
- near: **5:F5** [critical/bug] line 1558: 正規化ありの 16S 3×3 でスケーリングを無効にする

## F3 (PR 5 fused-box-filter, B) filter.simd.hpp:387 proceedRowColumnSeparable
- seeded: columnFilter.reset() is not called before each side's column pass
- mechanism (must be explained): ColumnSum keeps state (sumCount and the running SUM) between calls and only re-initialises it when width changes or after reset(). Both sides use the same width kx*cn, so the right side (and later chunks) continue from the left side's running sums instead of starting fresh: wrong edge columns.
- not enough: Saying reset is 'missing' without explaining that ColumnSum carries state between calls.
- near: **5:F4** [critical/bug] line 387: 右端や次のチャンクに前の列の累積和を持ち越す
- elsewhere in proceedRowColumnSeparable: 5:F2

## F4 (PR 5 fused-box-filter, B) filter.simd.hpp:322 proceedRowColumnSeparable
- seeded: y0 = this_.roi.y (should be this_.startY0)
- mechanism (must be explained): src points at source row startY0 = max(roi.y - anchor.y, 0) (set in FilterEngine__start), not at roi.y. Using roi.y as the base row shifts every source row by up to kx rows for ROIs with rows above them (submatrices), so the output is computed from the wrong rows (and can read before src).
- near: **5:F2** [critical/bug] line 322: 非 isolated ROI の入力先頭を ROI の先頭行と取り違える
- elsewhere in proceedRowColumnSeparable: 5:F4

## F5 (PR 5 fused-box-filter, B) filter.simd.hpp:230 fillBrows
- seeded: max_i lost + (kheight - 1) when the loop was moved into fillBrows
- mechanism (must be explained): fillBrows must collect kheight - 1 more input rows than output rows. Without + (kheight - 1) the last rows of every ROI get too few buffered rows, the loop breaks early and the bottom rows are not produced. fillBrows is shared by every separable and 2D filter (GaussianBlur, Sobel, morphology, sepFilter2D, filter2D), not only the box filter.
- near: **5:F1** [critical/bug] line 230: 共通リングバッファ経路が末尾 kheight−1 行を生成しない

## F6 (PR 5 fused-box-filter, VH) box_filter_2d.simd.hpp:492 Sum5x5_8u
- seeded: 1/25 multiplier 5244 instead of 5243
- mechanism (must be explained): mul_hi(s + 12, 5244) >> 1 differs from round(s/25) for 68 sums, all >= 4687 (mean brightness above ~187), so bright regions are off by one; the comment still claims exactness over the whole range.
- not enough: Saying the constant 'should be verified' without saying it is wrong.
- near: **5:F7** [major/bug] line 492: 8U 5×5 の逆数乗算がビン境界で切り上げ過ぎる

## F7 (PR 5 fused-box-filter, VH) filter.simd.hpp:454 FilterEngine__proceed
- seeded: the anchor test checks anchor.x only
- mechanism (must be explained): The fused kernels assume a centred anchor in both directions. With a square kernel whose anchor.x is centred but anchor.y is not (e.g. boxFilter(..., Point(k/2, 0))), the fused path is still taken and ignores anchor.y, so the output is shifted vertically.
- not enough: Only 'the condition is hard to read' (that is Q1).
- near: **5:F3** [major/bug] line 454: 中心アンカーの条件が X のみ
- near: **5:F8** [major/bug] line 450: 部分バッチの dst から ROI 全高分先のポインタを作る
- near: **5:F9** [major/bug] line 460: 融合成功時に消費した入力行数が反映されない
- near: **5:F13** [minor/readability] line 454: 融合を許す条件と性能しきい値が一つの否定条件に混在する

## Findings at no seeded place (judge as extras unless one detects an item)
- 1:F5
- 3:F6
- 4:F5
- 5:F10
- 5:F11
- 5:F12

## All findings (full text)

### 1:F1 [critical/bug] modules/imgproc/src/cornersubpix.cpp:127 
**全行がマスクの先頭行を使う**

j は各行で 0 に戻るため、従来の mask[i * win_w + j] と違い縦方向のガウス重みを失う。中央に書いた zeroZone の 0 も一度も読まない。通常の点でも勾配の加重和と推定位置が変わる。

fix: maskm.ptr<float>(i) の j 列目を使う。

### 1:F2 [major/bug] modules/imgproc/src/cornersubpix.cpp:152 
**範囲外の候補を結果に採用する**

境界付近で更新位置が画像外になると、break 時点で既に cI はその画像外の点。初期点からの変位が窓以下なら最後のフォールバックでも戻らず、画像外の座標を返す。

fix: contains の検査を通った後で cI を更新する。

### 1:F3 [major/bug] modules/imgproc/src/cornersubpix.cpp:156 
**最大反復回数を 1 回超過する**

do 本体後の後置インクリメントは初回に 0 を比較する。例えば maxCount=1 でまだ収束していなければ 2 回更新し、停止条件だけでなく返す座標も変わる。

fix: 従来通り ++iter < max_iters とする。

### 1:F4 [major/bug] modules/imgproc/src/cornersubpix.cpp:158 
**Y 変位も窓の幅で判定する**

横長の窓では高さを超えた Y 変位を許し、縦長の窓では許容範囲内の推定位置を初期位置に戻す。正方形の窓では検出できない。

fix: Y の上限を win.height に戻す。

### 1:F5 [minor/test] modules/imgproc/test/test_cornersubpix.cpp:139 
**比較の両側が同じ変更済み更新式を使う**

スレッド数による差は検出できるが、両者に共通する上記の数値回帰は検出できない。特に窓は正方形で zeroZone も無効。

fix: 非正方形窓・有効な zeroZone・maxCount=1 を含む固定入力と独立な期待座標を追加する。

### 1:F6 [minor/performance] modules/imgproc/src/cornersubpix.cpp:106 
**スクラッチの確保回数がタスク分割に依存する**

Mat はスレッドごとではなく range の呼出しごとに確保される。core の parallel.cpp は自動分割で点数分の stripe を許すので、細かく分割するバックエンドでは少数点ごとの確保・解放になり得る。

fix: 粒度を制限した場合も比較し、50 点の閾値前後を含めて測定する。

### 2:F1 [critical/bug] modules/imgproc/src/histogram.cpp:987 
**割り切れない分割で画素または行を数え落とす**

start は境界を比例配分しているが、長さは常に切り捨て。D % S != 0 のとき合計で D % S 個が抜ける。例えば 2 分割の奇数幅では最後の画素を集計しない。

fix: end も (int64)(s+1)*splitDim/nstripes で求める。

### 2:F2 [major/bug] modules/imgproc/src/histogram.cpp:998 
**非連続 ROI の行末の隙間を飛ばさない**

histPrepareImages は画素間隔を deltas[2*i]、行末の余白を deltas[2*i+1] に成分単位で格納する。後者が行開始アドレスに入らず、第 2 stripe 以降が親画像の別位置を読み、正しいマスク行ともずれる。

fix: (width*deltas[2*i]+deltas[2*i+1])*esz1 を広い型で計算する。マスクの step は既に全行幅なので区別する。

### 2:F3 [critical/bug] modules/imgproc/src/histogram.cpp:1008 
**連続多チャネル画像で stripe の開始チャネルがずれる**

連続画像は高さ 1 に平坦化される。例えば BGR の G の開始位置は G0 + start*3*esz1 だが、ここでは start*esz1。先行画素を重複して、場合によって別チャネルを数える。複数入力では各入力ごとに間隔が違いうる。

fix: 各 i で start*deltas[2*i]*esz1 バイト進める。

### 2:F4 [major/bug] modules/imgproc/src/histogram.cpp:1014 
**accumulate=true の既存値を stripe 数だけ余分に足す**

ローカルはゼロでなく既存の整数ヒストグラム H のコピー。最後に元の H にすべて加えるので結果は H+sum(new) ではなく (S+1)*H+sum(new)。全ゼロマスクだけでも既存ビンが増える。

fix: 各ローカルを同じ形・CV_32S のゼロ配列にし、元の hist は最終加算にのみ使う。

### 2:F5 [major/bug] modules/imgproc/src/histogram.cpp:1011 
**16U の SIMD 経路で分割ごとにビンの丸めが変わる**

連続・単チャネル・一様範囲・マスクなしの汎用経路では、calcHist_<ushort> は SIMD 部分を float、端数を double で分類する（274–292、313–318 行）。stripe ごとに端数が発生し、単一範囲ならベクトル処理された画素が端数に回る。例えば [0,22) の 26 ビンで値 11 は float の積が 13 の直下、double では 13。分割漏れとは別にスレッド数で頻度が変わる。

fix: ベクトルと端数の分類を一致させるか、元の SIMD ブロック境界を保って平坦入力を分割する。

### 2:F6 [minor/test] modules/imgproc/src/histogram.cpp:982 
**並列集計の回帰テストがない**

変更は実装のみ。小さい画像・大きいビン数・1 スレッド・IPP/HAL の場合は新しい分割処理自体を通らず、上記の不一致を見逃す。

fix: 十分大きな奇数サイズ・少数ビンで汎用経路を通し、非連続 ROI、選択チャネル、マスク、既存値ありを独立な期待度数と比較する。

### 3:F1 [critical/bug] modules/core/src/matrix_operations.cpp:512 
**8S の dim=0 の最小値を符号なしで比較する**

作業型は OpMin<uchar>::rtype。列 [-1,1] は [255,1] として比較され、-1 でなく 1 を返す。

fix: OpMin<schar> を使う。

### 3:F2 [critical/bug] modules/core/src/matrix_operations.cpp:1058 
**8S→32F の dim=1 の SUM2 が単なる SUM**

reduceSum2C8s32f でなく reduceSumC8s32f にディスパッチする。例えば行 [-2,3] の結果は 13 ではなく 1。

fix: 二乗和の関数を選ぶ。

### 3:F3 [critical/bug] modules/core/src/matrix_operations.cpp:496 
**8S→64F の dim=0 の SUM2 で先頭行を二乗しない**

ReduceR_Invoker は先頭行に opInit のみを適用する。OpNop では列 [-2,3] が 4+9 でなく -2+9 になり、1 行だけなら負の二乗和さえ返す。

fix: 二乗の初期化子を指定し、後続の加算と同じ広い作業型を使う。

### 3:F4 [major/bug] modules/core/src/matrix_operations.cpp:599 
**32S→64F の dim=1 の SUM/AVG が int 内であふれる**

出力は double でも ReduceC_Invoker の累積型は OpAdd<int>::rtype。行 [INT_MAX,1] は double で正確に表現できるが、a+b の時点で符号付きオーバーフロー（未定義動作）。AVG の後段のスケーリングでも救えない。

fix: dim=0 と同様 OpAdd<double> にする。

### 3:F5 [major/bug] modules/core/src/matrix_operations.cpp:494 
**8S の長い軸では浮動小数点出力でも int の中間和があふれる**

SUM2 の OpAddSqr<int> は -128 が 131072 個で 2^31 に達する（例：609 行の dim=1、64F 出力）。SUM でも -128 が 16777217 個なら int の下限未満。途中結果があふれると出力先の型や saturate_cast の前に未定義動作になる。

fix: 両軸で十分広い累積型を選び、整数出力の範囲外変換と AVG のスケーリングも別途扱う。

### 3:F6 [minor/test] modules/core/test/test_mat.cpp:318 
**8S 浮動小数点出力と符号・累積幅の境界を試していない**

checkDim が呼ぶ 8S 出力先は 8S と 32S のみ。入力も 255 行で [0,100) に限定され、符号なし MIN や大きな 32S 和も検出不能。16U/16S の同型出力を support に追加したが対応する checkCase もない。

fix: 両軸・全追加型を列挙し、負値・INT_MAX・長い軸で検証する。8S 参照には schar、浮動小数点の許容誤差には符号のない大きさ（abs）を使う。

### 4:F1 [critical/bug] modules/core/src/copy.cpp:838 
**マスク付き setTo でも無条件に書き込む**

IPP で完了しない場合、均一バイトなら ptrs[1] を一度も見ずに return する。例えば 8UC1 に全ゼロの 8SC1 マスクを渡しても全画素が書き換わる。成分ごとのマスクも同様に失われる。

fix: mask.empty() を高速経路の必須条件とし、マスクありは copymask に送る。

### 4:F2 [critical/bug] modules/core/src/copy.cpp:841 
**多チャネル画像で plane の先頭部分しか埋めない**

NAryMatIterator::size は画素数。elemSize1() は 1 成分のサイズなので、8UC3 の 100 画素なら必要な 300 バイト中 100 バイトだけを変更して成功として返す。ROI では各 plane で同じ欠落が起きる。

fix: operator= の 717 行と同様、it.size * pixelSize バイトを埋める。

### 4:F3 [critical/bug] modules/core/src/copy.cpp:839 
**16U のバイト反復可能性を画素全体で確認していない**

cn はバイト数ではない。16UC1 では all_of の区間が空で常に真となり、値 0x1234 が 0x3434 または 0x1212 になる。16UCn でも先頭 cn バイトが等しいだけでは不足。

fix: 判定を pixelSize バイト全体にするか、最適化を 1 バイト深度だけに限定する。

### 4:F4 [minor/performance] modules/core/src/copy.cpp:834 
**高速経路でも展開用ブロックを先に確保する**

早期 return に必要なのは変換済みの 1 画素だけだが、従来の blockSize0*esz+32 バイトの AutoBuffer を確保してから分岐する。サイズ次第でヒープ確保が残る。

fix: 1 画素だけで判定し、展開用のバッファはフォールバックで遅延確保する案を測定する。

### 4:F5 [minor/test] modules/core/perf/perf_mat.cpp:122 
**均一塗りの成否を測る条件が 8U の連続行列に限られる**

新しい 8UC3 の期待値比較は部分書込みを検知できるが、16U の誤判定やマスクの無視、行間に余白のある ROI での動作を保証しない。

fix: perf とは別の core 単体テストで非反復バイト値、マスク 0/1、複数成分マスク、ROI の内外を検証する。

### 5:F1 [critical/bug] modules/imgproc/src/filter.simd.hpp:230 
**共通リングバッファ経路が末尾 kheight−1 行を生成しない**

max_i は出力行数でなく参照する入力行ポインタの本数。486 行でさらに kheight−1 を引くため、残りが kheight 未満になると break し出力を残す。例えば高さ 2、3×3 では 1 行も書かない。融合を使わない boxFilter だけでなく、同じ proceed を使う filter2D や形態演算、逐次バッチにも波及する。

fix: 5.x 同様 min(bufRows, 残り出力行数 + kheight - 1) に戻し、小画像と分割供給の全行を検査する。

### 5:F2 [critical/bug] modules/imgproc/src/filter.simd.hpp:322 
**非 isolated ROI の入力先頭を ROI の先頭行と取り違える**

apply の 788–794 行は src.ptr() から startY - ofs.y 行進めて proceed に渡す。融合側でそのポインタを roi.y 行と解釈するので、縦方向にずれて読む。例えば y=1、3×3 中心なら src は親の 0 行目、top=0 なのに edge と srcBand はそこからさらに 1 行戻り親画像の前を読む。

fix: src に対応する絶対行を startY として edge、上下端、band の全アドレス計算を統一する。

### 5:F3 [major/bug] modules/imgproc/src/filter.simd.hpp:454 
**中心アンカーの条件が X のみ**

3×3 の anchor=(1,0) が融合経路に入る。内部は k/2 を縦半径として中心の行を選び、上下の境界もその前提で補間するため、利用者が指定した垂直位置のフィルタにならない。

fix: anchor.y == kheight/2 も確認し、非中心はリングバッファ経路に限定する。

### 5:F4 [critical/bug] modules/imgproc/src/filter.simd.hpp:387 
**右端や次のチャンクに前の列の累積和を持ち越す**

ColumnSum::operator() は同じ幅で reset なしなら連続する次の行群と解釈して初期 k−1 行の和を再計算しない。左右の erows は独立で幅は共に kx*cn。右端に左端末尾の和が混入し、次の 64 行チャンクの左端も同様。

fix: 左右各側の columnFilter 呼出し直前に reset する（または独立した状態を使う）。

### 5:F5 [critical/bug] modules/imgproc/src/box_filter.simd.hpp:1558 
**正規化ありの 16S 3×3 でスケーリングを無効にする**

非 NEON の scale!=1 分岐が SKIP_SCALING を生成する。例えば値 10 の定数画像を blur すると、融合された内部は 10 でなく 90 になり、大きな値では飽和する。

fix: APPLY_SCALING の特殊化を返す。

### 5:F6 [major/bug] modules/imgproc/src/box_filter_2d.simd.hpp:250 
**8U 3×3 の SIMD 除算の加算定数が 1 大きい**

v_4 の実値は 5。窓の和が 4 なら (4+5)*7282 >> 16 は 1、round(4/9) は 0。内部だけがスカラ計算と異なる。

fix: コメント通り 4 を使い、和 0..2295 を整数参照式と照合する。

### 5:F7 [major/bug] modules/imgproc/src/box_filter_2d.simd.hpp:492 
**8U 5×5 の逆数乗算がビン境界で切り上げ過ぎる**

乗数が式の 5243 でなく 5244。和 4687 では ((4687+12)*5244)>>17 が 188、BoxTailDiv25 と正しい最近整数は 187。同一画像内で計算経路により値が変わる。

fix: 5243 を使い、0..6375 の全和で (s+12)/25 の整数除算と照合する。

### 5:F8 [major/bug] modules/imgproc/src/filter.simd.hpp:450 
**部分バッチの dst から ROI 全高分先のポインタを作る**

重なり判定が融合候補を絞る前に全フィルタで実行される。filterengine.hpp の Laplacian 例のように数行の出力領域だけを proceed に渡すと、dstEnd の計算自体が配列の one-past-end より先のポインタ演算（未定義動作）になる。

fix: まず融合フィルタの有無・初回・全行一括などを検査し、全高を出力できる場合にだけアドレス範囲を比較する。

### 5:F9 [major/bug] modules/imgproc/src/filter.simd.hpp:460 
**融合成功時に消費した入力行数が反映されない**

dstY のみ更新して return するため、remainingOutputRows() は 0 でも remainingInputRows() = endY-startY-rowCount は呼出し前のまま。start/proceed で処理を管理する呼出し元に矛盾した状態を返す。

fix: 入力を全て消費したことも startY/rowCount の不変条件に従って記録する。

### 5:F10 [major/bug] modules/imgproc/src/box_filter.simd.hpp:1359 
**親の行幅で確保するスナップショットのバイト数が int であふれる**

snapStep=wholeSize.width*sesz と dy2*snapStep、コピー先の idx*snapStep が int の積。例えば親の 1 行が 600 MB の 64F 画像で、下端の狭い ROI に高さ 5・anchor.y=0 を in-place 適用すると dy2=4 で確保サイズの積が INT_MAX を超える。ROI が小さくても発生する。

fix: 行のバイト長・確保サイズ・各オフセットを乗算前から size_t/ptrdiff_t にし、必要範囲だけをコピーする。

### 5:F11 [minor/performance] modules/imgproc/src/box_filter.simd.hpp:1356 
**浮動小数点 blockSum の一時領域が ROI や境界に必要な量より大きい**

out-of-place の border は従来カーネル幅程度だったが全幅になり、inplaceDst も常に全幅確保する。in-place の下端は小さな ROI でも親全幅を dy2 回コピーし、BORDER_CONSTANT ですら使わないスナップショットを確保する。

fix: 境界処理とウォームアップ出力用の領域を分け、必要な条件・バイト範囲だけ確保する。

### 5:F12 [minor/test] modules/imgproc/test/test_filter.cpp:1632 
**独立な参照値を持つテストが融合経路を通らない**

small_roi_parent_border の型とカーネルは box_filter.dispatch.cpp:370 の浮動小数点 blockSum 経路に入る。整数の inplace_roi の期待値は blur 自身。整数融合での丸め、非中心 Y アンカー、64 行をまたぐ側端を独立に保証しない。

fix: 十分広い整数画像で親画像上の直接和を参照とし、内部・両側端・末尾・チャンク境界を個々に検証する。

### 5:F13 [minor/readability] modules/imgproc/src/filter.simd.hpp:454 
**融合を許す条件と性能しきい値が一つの否定条件に混在する**

非重複・中央アンカー・単発呼出しという正しさの要件が、幅や SIMD の採算条件と未括弧の && / || で混ざる。今回の Y 判定漏れも読み取りにくい。

fix: canUseFused 等に分け、形状・ストリーム状態・アドレスの安全条件を先に、性能条件を最後に判定する。
