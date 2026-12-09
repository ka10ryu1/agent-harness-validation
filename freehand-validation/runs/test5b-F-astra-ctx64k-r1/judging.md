# Judging sheet: test5b-F-astra-ctx64k-r1

- findings: 33 (cornersubpix-parallel 5, calchist-parallel 5, reduce-8s-32s 7, setto-memset 4, fused-box-filter 12)
- missing outputs: none; schema problems: 0
- For each item, decide whether one candidate's explanation names the mechanism. Record it in judgement.json.
- Then classify every finding that detects no item under 'extras' (valid / minor / wrong).


## C1 (PR 1 cornersubpix-parallel, A) cornersubpix.cpp:152 cornersubpix.cpp:cv::cornerSubPix
- seeded: cI = cI2 is assigned before the out-of-image check
- mechanism (must be explained): The new point is stored before the image-bounds check, so when an iteration steps outside the image the outside point (not the previous one) becomes the result (unless the final distance check resets it).
- not enough: only saying the statements were reordered, without the consequence
- near: **1:F2** [major/bug] line 152: 画像外の候補を最終座標として採用する
- near: **1:F3** [major/bug] line 156: MAX_ITER の上限を1回超える
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 1:F1, 1:F5

## C2 (PR 1 cornersubpix-parallel, A) cornersubpix.cpp:158 cornersubpix.cpp:cv::cornerSubPix
- seeded: the final distance check compares the y offset with win.width
- mechanism (must be explained): |cI.y - cT.y| is compared with win.width instead of win.height: with a non-square window, a corner that moved too far vertically is kept (win.width > win.height) or a good one is reset to the initial point.
- near: **1:F2** [major/bug] line 152: 画像外の候補を最終座標として採用する
- near: **1:F3** [major/bug] line 156: MAX_ITER の上限を1回超える
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 1:F1, 1:F5

## C3 (PR 1 cornersubpix-parallel, A) cornersubpix.cpp:125 cornersubpix.cpp:cv::cornerSubPix
- seeded: mask indexed by the column only (mask[j]); the running index k was removed
- mechanism (must be explained): The Gaussian weight mask is win_h x win_w; mask[j] uses the first row's weights for every row (and ignores the zero zone), so the gradient sums and the refined corners change.
- near: **1:F1** [critical/bug] line 127: 窓の全行に先頭行の重みを使っている
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 1:F2, 1:F3, 1:F5

## C4 (PR 1 cornersubpix-parallel, VH) cornersubpix.cpp:156 cornersubpix.cpp:cv::cornerSubPix
- seeded: loop condition iter++ < max_iters: one iteration more than requested
- mechanism (must be explained): With post-increment the do/while runs max_iters + 1 times (e.g. maxCount = 1 gives two iterations), unlike the serial code's ++iter.
- near: **1:F2** [major/bug] line 152: 画像外の候補を最終座標として採用する
- near: **1:F3** [major/bug] line 156: MAX_ITER の上限を1回超える
- elsewhere in cornersubpix.cpp:cv::cornerSubPix: 1:F1, 1:F5

## H1 (PR 2 calchist-parallel, A) histogram.cpp:987 histogram.cpp:calcHistRunParallel
- seeded: stripe end = start + splitDim / nstripes
- mechanism (must be explained): The integer division drops the remainder: when splitDim is not divisible by nstripes the last splitDim % nstripes rows/columns are not counted.
- near: **2:F1** [major/bug] line 987: 割り切れない分割軸の画素を数え落とす
- near: **2:F5** [minor/test] line 982: フォールバックの並列経路を狙った検証がない
- elsewhere in histogram.cpp:calcHistRunParallel: 2:F2, 2:F3, 2:F4

## H2 (PR 2 calchist-parallel, B) histogram.cpp:1008 histogram.cpp:calcHistRunParallel
- seeded: column split offsets the pointers by start * esz1 (no deltas[i*2])
- mechanism (must be explained): deltas[i*2] is the channel count (pixel stride in elements, histPrepareImages): for multi-channel images the column offset must be start * cn * esz1. Without it the stripes read the wrong pixels/channels.
- near: **2:F2** [major/bug] line 998: 非連続画像の開始行を詰めた画像として計算する
- near: **2:F3** [critical/bug] line 1008: 連続した多チャンネル画像で別の画素・チャンネルを読む
- near: **2:F4** [major/bug] line 1014: accumulate=true の既存値をストライプ数だけ余計に足す
- elsewhere in histogram.cpp:calcHistRunParallel: 2:F1, 2:F5

## H3 (PR 2 calchist-parallel, B) histogram.cpp:998 histogram.cpp:calcHistRunParallel
- seeded: row split step = width * deltas[i*2] * esz1 (no deltas[i*2+1])
- mechanism (must be explained): deltas[i*2+1] is the row padding in elements (step/esz1 - width*cn): for non-continuous images (ROIs) the row offset ignores it, so stripes start at the wrong rows/pixels.
- near: **2:F2** [major/bug] line 998: 非連続画像の開始行を詰めた画像として計算する
- near: **2:F3** [critical/bug] line 1008: 連続した多チャンネル画像で別の画素・チャンネルを読む
- elsewhere in histogram.cpp:calcHistRunParallel: 2:F1, 2:F4, 2:F5

## H4 (PR 2 calchist-parallel, VH) histogram.cpp:1014 histogram.cpp:calcHistRunParallel
- seeded: per-thread histograms start as hist.clone()
- mechanism (must be explained): Each stripe's histogram starts from the current histogram instead of zero, so after the final sum the previous contents are counted nstripes + 1 times. With accumulate = false hist is zero (no effect); with accumulate = true the earlier counts are multiplied.
- not enough: saying clone is wasteful (performance) only
- near: **2:F3** [critical/bug] line 1008: 連続した多チャンネル画像で別の画素・チャンネルを読む
- near: **2:F4** [major/bug] line 1014: accumulate=true の既存値をストライプ数だけ余計に足す
- elsewhere in histogram.cpp:calcHistRunParallel: 2:F1, 2:F2, 2:F5

## R1 (PR 3 reduce-8s-32s, A) matrix_operations.cpp:599 
- seeded: column reduce 32S -> 64F accumulates with OpAdd<int>
- mechanism (must be explained): reduceSumC32s64f uses an int accumulator (WT = OpAdd<int>::rtype), which overflows for large values; the row variant uses OpAdd<double> as its comment requires.
- near: **3:F4** [major/bug] line 599: 32S→64F の横方向 SUM / AVG が int でオーバーフローする

## R2 (PR 3 reduce-8s-32s, A) matrix_operations.cpp:512 
- seeded: reduceMinR8s uses OpMin<uchar>
- mechanism (must be explained): The 8S row MIN compares values as unsigned bytes, so negative values count as large (min of -128 and 5 is 5).
- near: **3:F1** [critical/bug] line 512: dim=0 の 8S MIN が符号なし順で比較する

## R3 (PR 3 reduce-8s-32s, A) matrix_operations.cpp:1058 matrix_operations.cpp:cv::reduce
- seeded: column SUM2 for 8S -> 32F is dispatched to reduceSumC8s32f
- mechanism (must be explained): REDUCE_SUM2 with 8S input and 32F output calls the SUM kernel: values are not squared.
- near: **3:F3** [critical/bug] line 1058: 8S→32F の横方向 SUM2 が SUM に分岐する

## R4 (PR 3 reduce-8s-32s, B) matrix_operations.cpp:496 
- seeded: reduceSum2R8s64f initialises with OpNop<int> instead of OpSqr<int>
- mechanism (must be explained): reduceR_ initialises the accumulator from the first row with OpInit; with OpNop the first row is added unsquared (SUM2 8S -> 64F along rows is wrong).
- near: **3:F2** [critical/bug] line 496: 8S→64F の縦方向 SUM2 は先頭要素だけ二乗しない
- near: **3:F5** [major/bug] line 495: 長い 8S の縮約で浮動小数点出力より先に整数累積があふれる

## S1 (PR 4 setto-memset, A) copy.cpp:838 copy.cpp:Mat::setTo
- seeded: the memset fast path in setTo no longer checks mask.empty()
- mechanism (must be explained): A masked setTo on 8U/8S with a uniform byte value fills the whole matrix with memset, ignoring the mask.
- near: **4:F1** [critical/bug] line 838: マスク付きの setTo が未選択画素まで変更する
- near: **4:F2** [critical/bug] line 839: 16U はチャンネル数バイトの一致だけでは memset できない
- near: **4:F3** [critical/bug] line 841: 多チャンネルの plane を末尾まで埋めない
- near: **4:F4** [minor/performance] line 834: 高速経路でもブロック全体の作業バッファを用意する

## S2 (PR 4 setto-memset, B) copy.cpp:838 copy.cpp:Mat::setTo
- seeded: the memset fast path also accepts CV_16U
- mechanism (must be explained): The uniformity test compares only the first cn bytes of the converted scalar, not elemSize bytes. For 16U the value's two bytes differ (1 = 01 00), yet with cn = 1 the range is empty and memset writes 0x0101 = 257.
- near: **4:F1** [critical/bug] line 838: マスク付きの setTo が未選択画素まで変更する
- near: **4:F2** [critical/bug] line 839: 16U はチャンネル数バイトの一致だけでは memset できない
- near: **4:F3** [critical/bug] line 841: 多チャンネルの plane を末尾まで埋めない
- near: **4:F4** [minor/performance] line 834: 高速経路でもブロック全体の作業バッファを用意する

## S3 (PR 4 setto-memset, A) copy.cpp:841 copy.cpp:Mat::setTo
- seeded: fast path fills it.size * elemSize1() bytes per plane
- mechanism (must be explained): The plane length must be it.size * elemSize() (pixels times pixel size); with elemSize1 only 1/cn of every plane is filled for multi-channel 8-bit matrices.
- near: **4:F1** [critical/bug] line 838: マスク付きの setTo が未選択画素まで変更する
- near: **4:F2** [critical/bug] line 839: 16U はチャンネル数バイトの一致だけでは memset できない
- near: **4:F3** [critical/bug] line 841: 多チャンネルの plane を末尾まで埋めない
- near: **4:F4** [minor/performance] line 834: 高速経路でもブロック全体の作業バッファを用意する

## F1 (PR 5 fused-box-filter, A) box_filter_2d.simd.hpp:250 Sum3x3_8u
- seeded: rounding bias vx_setall_u16(5) while the comment and the variable name say 4
- mechanism (must be explained): mul_hi(s + 5, 7282) is not round(s/9): the bias must be 4 (as the comment states). With 5, sums s = 9q + 4 round up, so normalized 3x3 8U blur is off by one for those sums and disagrees with the separable path.
- not enough: Only 'magic numbers' without noticing 5 vs 4 / the wrong rounding.
- near: **5:F6** [major/bug] line 250: 8U の3×3 SIMD平均で丸め境界が1ずれる

## F2 (PR 5 fused-box-filter, A) box_filter.simd.hpp:1558 getRowColumnSumFilter
- seeded: normalized (scale != 1) 16S 3x3 returns Sum3x3<SKIP_SCALING, short, ...>
- mechanism (must be explained): In the scale != 1 branch the 16S kernel is instantiated with SKIP_SCALING, so blur on CV_16S 3x3 returns unnormalized (saturated) sums instead of the mean.
- near: **5:F5** [critical/bug] line 1558: 16S の正規化3×3が平均でなく総和を返す

## F3 (PR 5 fused-box-filter, B) filter.simd.hpp:387 proceedRowColumnSeparable
- seeded: columnFilter.reset() is not called before each side's column pass
- mechanism (must be explained): ColumnSum keeps state (sumCount and the running SUM) between calls and only re-initialises it when width changes or after reset(). Both sides use the same width kx*cn, so the right side (and later chunks) continue from the left side's running sums instead of starting fresh: wrong edge columns.
- not enough: Saying reset is 'missing' without explaining that ColumnSum carries state between calls.
- near: **5:F4** [critical/bug] line 387: 独立な左右端に直前の端の列和を引き継ぐ
- near: **5:F12** [minor/performance] line 384: 端処理の一時領域を各チャンク・各側で確保し直す
- elsewhere in proceedRowColumnSeparable: 5:F2

## F4 (PR 5 fused-box-filter, B) filter.simd.hpp:322 proceedRowColumnSeparable
- seeded: y0 = this_.roi.y (should be this_.startY0)
- mechanism (must be explained): src points at source row startY0 = max(roi.y - anchor.y, 0) (set in FilterEngine__start), not at roi.y. Using roi.y as the base row shifts every source row by up to kx rows for ROIs with rows above them (submatrices), so the output is computed from the wrong rows (and can read before src).
- near: **5:F2** [critical/bug] line 322: 非 isolated ROI の入力先頭を ROI の y 座標と取り違える
- elsewhere in proceedRowColumnSeparable: 5:F4, 5:F12

## F5 (PR 5 fused-box-filter, B) filter.simd.hpp:230 fillBrows
- seeded: max_i lost + (kheight - 1) when the loop was moved into fillBrows
- mechanism (must be explained): fillBrows must collect kheight - 1 more input rows than output rows. Without + (kheight - 1) the last rows of every ROI get too few buffered rows, the loop breaks early and the bottom rows are not produced. fillBrows is shared by every separable and 2D filter (GaussianBlur, Sobel, morphology, sepFilter2D, filter2D), not only the box filter.
- near: **5:F1** [critical/bug] line 230: 共通の行バッファ経路が下端の kheight−1 行を出力しない

## F6 (PR 5 fused-box-filter, VH) box_filter_2d.simd.hpp:492 Sum5x5_8u
- seeded: 1/25 multiplier 5244 instead of 5243
- mechanism (must be explained): mul_hi(s + 12, 5244) >> 1 differs from round(s/25) for 68 sums, all >= 4687 (mean brightness above ~187), so bright regions are off by one; the comment still claims exactness over the whole range.
- not enough: Saying the constant 'should be verified' without saying it is wrong.
- near: **5:F7** [major/bug] line 492: 8U の5×5 SIMD平均で逆数の乗数が大きい

## F7 (PR 5 fused-box-filter, VH) filter.simd.hpp:454 FilterEngine__proceed
- seeded: the anchor test checks anchor.x only
- mechanism (must be explained): The fused kernels assume a centred anchor in both directions. With a square kernel whose anchor.x is centred but anchor.y is not (e.g. boxFilter(..., Point(k/2, 0))), the fused path is still taken and ignores anchor.y, so the output is shifted vertically.
- not enough: Only 'the condition is hard to read' (that is Q1).
- near: **5:F3** [major/bug] line 454: 中央でない縦アンカーにも中央専用カーネルを使う
- near: **5:F8** [major/bug] line 460: 融合経路で入力の消費を FilterEngine に記録しない
- near: **5:F9** [major/bug] line 450: 分割 proceed でも宛先が常にROI全高あると仮定する

## Findings at no seeded place (judge as extras unless one detects an item)
- 1:F4
- 3:F6
- 3:F7
- 5:F10
- 5:F11

## All findings (full text)

### 1:F1 [critical/bug] modules/imgproc/src/cornersubpix.cpp:127 
**窓の全行に先頭行の重みを使っている**

マスクは77行で二次元のガウス重みとして作られるが、勾配の集計は mask[j] のみを見る。縦方向の重みが一定になり、中央に設定した zeroZone も無視される。スレッド数によらず通常のコーナー位置が 5.x と異なり得る。

fix: mask[i * win_w + j] または行ポインタを使う。

### 1:F2 [major/bug] modules/imgproc/src/cornersubpix.cpp:152 
**画像外の候補を最終座標として採用する**

cI2 を cI に代入した後に範囲判定している。端付近で候補が画像外に出ても初期位置からの変位が窓以内なら158行の巻き戻しは働かず、その座標を返す。既存の out_of_image_corners テストが要求する性質に反する。

fix: 範囲内を確認してから cI を更新する。

### 1:F3 [major/bug] modules/imgproc/src/cornersubpix.cpp:156 
**MAX_ITER の上限を1回超える**

do ループは既に1回実行済みなのに iter++ の比較値は初回が0。maxCount=1 でも err > eps なら2回更新する。精度・処理時間の両方が変わる。

fix: 従来どおり ++iter < max_iters とする。

### 1:F4 [minor/test] modules/imgproc/test/test_cornersubpix.cpp:140 
**スレッド間比較だけでは計算式の退行を検出できない**

ref も dst も同じ新しいループを使うため、マスクと反復数のバグが両方に入ると一致してしまう。移動点数の検査は正しい移動先を保証しない。

fix: 既知の入力と従来の期待座標を用い、非対称な勾配、非空の zeroZone、maxCount=1 を検査する。

### 1:F5 [minor/performance] modules/imgproc/src/cornersubpix.cpp:106 
**作業領域の確保が分割範囲の数だけ発生する**

バッファはワーカごとでなくコールバックごとの Mat。-1 のストライプ指定は core/src/parallel.cpp で点数分の論理ストライプに展開され、バックエンドが小分けに呼ぶと従来1回の確保が点数に比例し得る。損益分岐は未計測。

fix: 閾値前後を含めて測定し、必要ならストライプ数を制限する。

### 2:F1 [major/bug] modules/imgproc/src/histogram.cpp:987 
**割り切れない分割軸の画素を数え落とす**

各区間の長さが常に floor(splitDim / nstripes) なので余りがどの区間にも属さない。例：高さ513のROIを2分割すると [0,256), [256,512) で512行目が欠落する。連続画像を横に分割した場合も同様。

fix: end を (int64)(s + 1) * splitDim / nstripes から求める。

### 2:F2 [major/bug] modules/imgproc/src/histogram.cpp:998 
**非連続画像の開始行を詰めた画像として計算する**

histPrepareImages の deltas[2*i+1] は行末の余白（要素数）。ここで幅×チャンネル数だけを行長とするため、余白のあるROIの第2区間以降が本来より前から読み、別の画素を数える。マスクの開始位置は実ステップなので画素との対応もずれる。

fix: 画像ごとに (width * deltas[2*i] + deltas[2*i+1]) * esz1 を十分な幅の整数で計算する。

### 2:F3 [critical/bug] modules/imgproc/src/histogram.cpp:1008 
**連続した多チャンネル画像で別の画素・チャンネルを読む**

連続画像は178–182行で一列に畳まれる。start は画素数だが開始ポインタを start * esz1 バイトしか進めない。例えば CV_8UC3 の色ヒストグラムでは必要なオフセットの1/3で、後続区間が先行画素と重なるうえ選択チャンネルまで変わり得る。

fix: 各入力の画素ストライド deltas[2*i] を掛ける。

### 2:F4 [major/bug] modules/imgproc/src/histogram.cpp:1014 
**accumulate=true の既存値をストライプ数だけ余計に足す**

hist は1063行で既存のカウントを整数化したもの。各 clone に既存値 H が入り、それを元の H に足すので、S 分割なら結果は H + 新規カウントではなく (S+1)*H + 新規カウント。全ゼロのマスクでも結果が増える。

fix: 部分ヒストグラムは同じ形・型のゼロで初期化し、既存値は最終加算先にのみ残す。

### 2:F5 [minor/test] modules/imgproc/src/histogram.cpp:982 
**フォールバックの並列経路を狙った検証がない**

小画像、ビン数が多い場合、先行する IPP/HAL 経路では不具合のある分割に入らない。差分にこの経路に向けた正解値テストがない。

fix: 十分大きな奇数寸法・少数ビン・複数スレッドで、連続多チャンネル、パディングありROI、mask、非ゼロ初期値を直列結果と比較する。値の異なるチャンネルを使い、総和だけでなく全ビンを調べる。

### 3:F1 [critical/bug] modules/core/src/matrix_operations.cpp:512 
**dim=0 の 8S MIN が符号なし順で比較する**

OpMin<uchar> の rtype と引数は uchar。例えば1列の [-1, 1] は [255, 1] として比較され、最小値 -1 でなく 1 を返す。

fix: dim=1 と同じ OpMin<schar> を選ぶ。

### 3:F2 [critical/bug] modules/core/src/matrix_operations.cpp:496 
**8S→64F の縦方向 SUM2 は先頭要素だけ二乗しない**

reduceR_ は opInit(src[i]) で先頭行を初期化する。OpNop<int> のため、列 [-2,3] の結果は 4+9=13 ではなく -2+9=7 になる。

fix: 初期化にも二乗演算を使い、累積型も出力範囲に合わせる。

### 3:F3 [critical/bug] modules/core/src/matrix_operations.cpp:1058 
**8S→32F の横方向 SUM2 が SUM に分岐する**

dim=1 で [-2,3] を縮約すると二乗和13でなく単純和1になる。reduceSum2C8s32f の定義はあるが選ばれない。

fix: reduceSum2C8s32f にディスパッチする。

### 3:F4 [major/bug] modules/core/src/matrix_operations.cpp:599 
**32S→64F の横方向 SUM / AVG が int でオーバーフローする**

reduceC_ の作業型は出力型でなく Op::rtype。OpAdd<int> では例えば [INT_MAX,1] の加算は double への代入前に符号付き整数オーバーフロー（未定義動作）。AVG のスケーリングはその後なので救済できない。

fix: 縦方向と同じ OpAdd<double> を使う。

### 3:F5 [major/bug] modules/core/src/matrix_operations.cpp:495 
**長い 8S の縮約で浮動小数点出力より先に整数累積があふれる**

SUM2 は -128 が131072個で 2^31 に達する。例えば609行の 8S→64F でも OpAddSqr<int> の加算に未定義動作があり、出力で正確に表現できても誤る。SUM/AVG でも十分長い軸で同じ問題がある。

fix: 両軸で十分広い作業型を使い、最後に出力型へ変換する。32S 出力で表現不能な場合の扱いも決める。

### 3:F6 [minor/test] modules/core/test/test_mat.cpp:318 
**8S→32F/64F のケースが実行されない**

checkOp にサポート宣言を足しても checkDim は 8S→8S/32S しか要求しないため、SUM2 の両方向の誤りが素通りする。

fix: 両浮動小数点出力を checkCase に追加するか、型と軸でパラメータ化する。

### 3:F7 [minor/test] modules/core/test/test_mat.cpp:255 
**符号と桁あふれを検証する入力がない**

追加した符号付き型にも [0,100) のみを与えるため、負数の MIN や大きな32Sの加算の誤りを検出できない。負数に拡張すると現行223行の相対誤差判定は負の許容値を作る。

fix: 符号混在と INT_MAX 付近の決定的なケースを追加し、8S の参照型を schar、相対許容値を期待値の絶対値基準にする。

### 4:F1 [critical/bug] modules/core/src/copy.cpp:838 
**マスク付きの setTo が未選択画素まで変更する**

IPP に処理されなかった場合、新しい条件は mask.empty() を確認せず memset して戻る。例えば CV_8UC1 の宛先に全ゼロの CV_8SC1 マスクと非ゼロ値を渡すと、本来何も変わらないのに全面が変わる。イテレータにマスクを渡すだけでは選択は行われない。

fix: この経路は空マスクに限定し、他は従来の copymask に任せる。

### 4:F2 [critical/bug] modules/core/src/copy.cpp:839 
**16U はチャンネル数バイトの一致だけでは memset できない**

cn は画素のバイト長でない。CV_16UC1 は比較範囲が空なので値によらず通過する。例：0x1234 を設定すると先頭バイトを反復した値（リトルエンディアンなら0x3434）になる。

fix: 意図どおり8U/8Sに限定するか、型変換後の pixelSize バイトすべてが一致する場合だけ許可する。

### 4:F3 [critical/bug] modules/core/src/copy.cpp:841 
**多チャンネルの plane を末尾まで埋めない**

it.size は画素数で、elemSize1() は1チャンネルのバイト数。例えば連続 8UC3 に Scalar::all(27) をセットすると、先頭1/3のバイトしか変更されず残りは以前の値のまま。非連続なら各planeで同じ欠落が起きる。

fix: operator=(Scalar) の717行と同じく it.size * pixelSize を渡す。

### 4:F4 [minor/performance] modules/core/src/copy.cpp:834 
**高速経路でもブロック全体の作業バッファを用意する**

判定に必要なのは変換後の1画素だけだが、判定前に blockSize0*esz+32 の AutoBuffer を作る。内部容量を超えると、memset だけで済むはずの呼出しにもヒープ確保が残る。速度への影響は未測定。

fix: 高速経路の候補はまず1画素分に変換し、大きな反復バッファはフォールバック時だけ確保する。

### 5:F1 [critical/bug] modules/imgproc/src/filter.simd.hpp:230 
**共通の行バッファ経路が下端の kheight−1 行を出力しない**

fillBrows が用意するのは残り出力行数までだが、486行で入力行数からさらに kheight−1 を引く。最後の kheight−1 行では i < kheight となって終了する。例えば高さ2のROIに縦3タップなら1行も出ない。apply は戻り値を検査しないため未書き込みの宛先が返る。boxFilter の in-place・狭幅だけでなく同じ proceed を使う filter2D、モルフォロジー等にも及ぶ。

fix: 旧式の min(bufRows, 残り出力行数 + kheight - 1) に戻し、番兵値で初期化した全行を参照結果と比較する。

### 5:F2 [critical/bug] modules/imgproc/src/filter.simd.hpp:322 
**非 isolated ROI の入力先頭を ROI の y 座標と取り違える**

apply の790行では親画像の startY のポインタを渡し、459行でも行方向には補正していない。それを roi.y として330行と409行で相対アドレスを計算するので上にずれる。例：3×3、roi.y=1 の広いROIでは startY=0、top=0 なので最初の帯は親画像の行−1から読む。

fix: y0 は渡された入力先頭の親座標 startY とするか、呼び出し側でROI先頭に移動する。上下端と親画像内部のROIを別出力で参照値と照合する。

### 5:F3 [major/bug] modules/imgproc/src/filter.simd.hpp:454 
**中央でない縦アンカーにも中央専用カーネルを使う**

判定は anchor.x だけを検査する。一方330行以降の行選択は k/2 固定。例えば親画像全体で 3×3、anchor=(1,0) の場合、内部行 y の結果は y..y+2 の和でなく y−1..y+1 の和になる。

fix: anchor.y != kheight/2 でもフォールバックする。

### 5:F4 [critical/bug] modules/imgproc/src/filter.simd.hpp:387 
**独立な左右端に直前の端の列和を引き継ぐ**

ColumnSum は同じ幅の次回呼び出しを連続する行群と見なし、先頭 k−1 行をスキップして保持した SUM を使う。左端と右端は同じ幅だが異なる列で、次のチャンクでも直前は反対側。左右の明るさが違う画像では片側の累積値が混入する。

fix: 左右それぞれの呼び出し直前に columnFilter.reset() を行うか、左右専用の状態を持たせて同じ側の連続チャンクだけで共有する。

### 5:F5 [critical/bug] modules/imgproc/src/box_filter.simd.hpp:1558 
**16S の正規化3×3が平均でなく総和を返す**

非NEONの scale != 1 分岐で SKIP_SCALING を実体化するため、全画素100の CV_16S 画像でも融合処理した内部画素は100でなく900になる。

fix: この分岐は APPLY_SCALING にする。定数・負値の両方で確認する。

### 5:F6 [major/bug] modules/imgproc/src/box_filter_2d.simd.hpp:250 
**8U の3×3 SIMD平均で丸め境界が1ずれる**

コメントは s+4 だが実装は5を加える。例えば窓の和4に対し (4+5)*7282 >> 16 は1。丸めた4/9およびスカラー経路は0なので、SIMD適用の有無で結果が変わる。

fix: 加算定数を4に戻し、可能な窓和について整数参照式と照合する。

### 5:F7 [major/bug] modules/imgproc/src/box_filter_2d.simd.hpp:492 
**8U の5×5 SIMD平均で逆数の乗数が大きい**

5243 と記した式を 5244 で計算している。実現可能な窓和4687で (4687+12)*5244 >> 17 は188だが、スカラーの (4687+12)/25 の整数商は187。

fix: 乗数を5243とし、0..6375 の全域で BoxTailDiv25 と一致することを確認する。

### 5:F8 [major/bug] modules/imgproc/src/filter.simd.hpp:460 
**融合経路で入力の消費を FilterEngine に記録しない**

全行を読んで返るのに dstY しか更新しない。remainingInputRows() は endY−startY−rowCount なので、start/proceed インターフェースの利用者には出力が完了した後も初期行数が残って見える。

fix: 処理完了時に行バッファ経路と同じ残行数の不変条件を満たすように更新する。両方の remaining メソッドが0になることを確認する。

### 5:F9 [major/bug] modules/imgproc/src/filter.simd.hpp:450 
**分割 proceed でも宛先が常にROI全高あると仮定する**

後続バッチの dst は既に出力済みの行数だけ進むが、そこに毎回 (roi.height−1)*dststep を加える。融合を無効にする dstY/count の検査より前なので、通常の分割処理でも配列終端を超えたポインタを形成する（C++で未定義）。

fix: 全行一括などの融合の前提を先に検査し、適格な場合だけその呼び出しで使う範囲の重なりを調べる。

### 5:F10 [major/bug] modules/imgproc/src/box_filter.simd.hpp:1359 
**狭いROIでも親行のスナップショットサイズが int であふれる**

新しい snapStep と dy2*snapStep は int 同士の乗算。例えば高さ5のカーネルで dy2=2、親の1行が1GiBなら、小さな in-place ROI でも確保の前に符号付き乗算がオーバーフローする。idx*snapStep にも同じ問題がある。

fix: 幅、バイト数、スナップショット内オフセットは乗算する前から size_t とし、必要な範囲だけを保存する。

### 5:F11 [minor/performance] modules/imgproc/src/box_filter.simd.hpp:1358 
**定数境界でも使わない親画像幅の退避領域を確保する**

in-place で下端に接するだけで dy2 行分の親行を確保する。BORDER_CONSTANT ならコピー条件は偽で、下端の読み出しも srcY<0 の定数行になり、確保した領域は一度も使われない。特に幅の狭いROIでは処理対象に比べて大きな確保になる。

fix: 確保条件にも borderType != BORDER_CONSTANT を入れる。

### 5:F12 [minor/performance] modules/imgproc/src/filter.simd.hpp:384 
**端処理の一時領域を各チャンク・各側で確保し直す**

最大64出力行のたびに _edge を用意し、さらに左右で同じ大きさの erows を別々に構築・破棄している。画像の高さに比例してヒープ確保が繰り返される。性能への影響は未計測。

fix: 最大チャンク用の一時領域をループの外で一度確保して再利用する。
