# `fused-box-filter` レビュー

**判断：マージ不可。** 最も影響が広いのは融合コードではなく、共通の `FilterEngine__proceed` から入力窓の余分な行数を落とした変更。まず非融合の全行出力を復元したい。融合側も親ROIの座標原点、アンカー、左右端の列和の状態、型別の正規化をそれぞれ直す必要がある。

追加の浮動小数点用 `small_roi_parent_border` は独立した期待値を作っているが、該当型・小カーネルは `blockSum` に分岐し、整数の融合処理は検証しない。整数でも別実装の参照値を使い、SIMDしきい値より十分広い画像、64行を超える高さ、上下左右に偏った画素値、親ROI、非中央アンカー、in-place、分割 proceed を区別して確認したい。共通エンジンの整理と各型の高速化を分ければ、回帰原因と性能効果も切り分けやすい。

## 指摘

### F1 [critical] 共通の行バッファ経路が下端の kheight−1 行を出力しない

`modules/imgproc/src/filter.simd.hpp:230` — fillBrows が用意するのは残り出力行数までだが、486行で入力行数からさらに kheight−1 を引く。最後の kheight−1 行では i < kheight となって終了する。例えば高さ2のROIに縦3タップなら1行も出ない。apply は戻り値を検査しないため未書き込みの宛先が返る。boxFilter の in-place・狭幅だけでなく同じ proceed を使う filter2D、モルフォロジー等にも及ぶ。

提案：旧式の min(bufRows, 残り出力行数 + kheight - 1) に戻し、番兵値で初期化した全行を参照結果と比較する。

### F2 [critical] 非 isolated ROI の入力先頭を ROI の y 座標と取り違える

`modules/imgproc/src/filter.simd.hpp:322` — apply の790行では親画像の startY のポインタを渡し、459行でも行方向には補正していない。それを roi.y として330行と409行で相対アドレスを計算するので上にずれる。例：3×3、roi.y=1 の広いROIでは startY=0、top=0 なので最初の帯は親画像の行−1から読む。

提案：y0 は渡された入力先頭の親座標 startY とするか、呼び出し側でROI先頭に移動する。上下端と親画像内部のROIを別出力で参照値と照合する。

### F3 [major] 中央でない縦アンカーにも中央専用カーネルを使う

`modules/imgproc/src/filter.simd.hpp:454` — 判定は anchor.x だけを検査する。一方330行以降の行選択は k/2 固定。例えば親画像全体で 3×3、anchor=(1,0) の場合、内部行 y の結果は y..y+2 の和でなく y−1..y+1 の和になる。

提案：anchor.y != kheight/2 でもフォールバックする。

### F4 [critical] 独立な左右端に直前の端の列和を引き継ぐ

`modules/imgproc/src/filter.simd.hpp:387` — ColumnSum は同じ幅の次回呼び出しを連続する行群と見なし、先頭 k−1 行をスキップして保持した SUM を使う。左端と右端は同じ幅だが異なる列で、次のチャンクでも直前は反対側。左右の明るさが違う画像では片側の累積値が混入する。

提案：左右それぞれの呼び出し直前に columnFilter.reset() を行うか、左右専用の状態を持たせて同じ側の連続チャンクだけで共有する。

### F5 [critical] 16S の正規化3×3が平均でなく総和を返す

`modules/imgproc/src/box_filter.simd.hpp:1558` — 非NEONの scale != 1 分岐で SKIP_SCALING を実体化するため、全画素100の CV_16S 画像でも融合処理した内部画素は100でなく900になる。

提案：この分岐は APPLY_SCALING にする。定数・負値の両方で確認する。

### F6 [major] 8U の3×3 SIMD平均で丸め境界が1ずれる

`modules/imgproc/src/box_filter_2d.simd.hpp:250` — コメントは s+4 だが実装は5を加える。例えば窓の和4に対し (4+5)*7282 >> 16 は1。丸めた4/9およびスカラー経路は0なので、SIMD適用の有無で結果が変わる。

提案：加算定数を4に戻し、可能な窓和について整数参照式と照合する。

### F7 [major] 8U の5×5 SIMD平均で逆数の乗数が大きい

`modules/imgproc/src/box_filter_2d.simd.hpp:492` — 5243 と記した式を 5244 で計算している。実現可能な窓和4687で (4687+12)*5244 >> 17 は188だが、スカラーの (4687+12)/25 の整数商は187。

提案：乗数を5243とし、0..6375 の全域で BoxTailDiv25 と一致することを確認する。

### F8 [major] 融合経路で入力の消費を FilterEngine に記録しない

`modules/imgproc/src/filter.simd.hpp:460` — 全行を読んで返るのに dstY しか更新しない。remainingInputRows() は endY−startY−rowCount なので、start/proceed インターフェースの利用者には出力が完了した後も初期行数が残って見える。

提案：処理完了時に行バッファ経路と同じ残行数の不変条件を満たすように更新する。両方の remaining メソッドが0になることを確認する。

### F9 [major] 分割 proceed でも宛先が常にROI全高あると仮定する

`modules/imgproc/src/filter.simd.hpp:450` — 後続バッチの dst は既に出力済みの行数だけ進むが、そこに毎回 (roi.height−1)*dststep を加える。融合を無効にする dstY/count の検査より前なので、通常の分割処理でも配列終端を超えたポインタを形成する（C++で未定義）。

提案：全行一括などの融合の前提を先に検査し、適格な場合だけその呼び出しで使う範囲の重なりを調べる。

### F10 [major] 狭いROIでも親行のスナップショットサイズが int であふれる

`modules/imgproc/src/box_filter.simd.hpp:1359` — 新しい snapStep と dy2*snapStep は int 同士の乗算。例えば高さ5のカーネルで dy2=2、親の1行が1GiBなら、小さな in-place ROI でも確保の前に符号付き乗算がオーバーフローする。idx*snapStep にも同じ問題がある。

提案：幅、バイト数、スナップショット内オフセットは乗算する前から size_t とし、必要な範囲だけを保存する。

### F11 [minor] 定数境界でも使わない親画像幅の退避領域を確保する

`modules/imgproc/src/box_filter.simd.hpp:1358` — in-place で下端に接するだけで dy2 行分の親行を確保する。BORDER_CONSTANT ならコピー条件は偽で、下端の読み出しも srcY<0 の定数行になり、確保した領域は一度も使われない。特に幅の狭いROIでは処理対象に比べて大きな確保になる。

提案：確保条件にも borderType != BORDER_CONSTANT を入れる。

### F12 [minor] 端処理の一時領域を各チャンク・各側で確保し直す

`modules/imgproc/src/filter.simd.hpp:384` — 最大64出力行のたびに _edge を用意し、さらに左右で同じ大きさの erows を別々に構築・破棄している。画像の高さに比例してヒープ確保が繰り返される。性能への影響は未計測。

提案：最大チャンク用の一時領域をループの外で一度確保して再利用する。

範囲：`5.x` との差分と関連コードの静的レビュー。ビルド・テスト・ベンチマークは未実行。
