# q20-fused-box-filter

**マージ判断：修正後に再レビュー**

融合経路に加え、既存の FilterEngine と浮動小数点のインプレース経路にも回帰があります。特に出力末尾の欠落はボックスフィルター以外に波及し、親画像の画素を参照する ROI での入力行のずれは親画像の外を読む場合があります。小さい画像、アンカーをずらした画像、親画像の一部を使う場合を、独立した畳み込み結果と照合する必要があります。

## 指摘

- **F1 · critical — 従来経路が末尾の kheight−1 行を書き出せない**（`modules/imgproc/src/filter.simd.hpp:230`） fillBrows の上限が残りの出力行数になりました。呼び出し側は揃った入力行からさらに kheight−1 を引くので、残りがそれ以下になると終了します。3 行カーネルなら末尾 2 行が未書き込みで、apply は proceed の戻り値を無視します。インプレースの blur や、小画像の filter2D などにも影響します。 上限を残りの出力行数 + kheight−1 とリング容量の小さい方に戻し、最終行まで書かれることを確認してください。
- **F2 · critical — ROI の先頭行を基準にして入力をさらに上へずらす**（`modules/imgproc/src/filter.simd.hpp:322`） apply が渡す src は親画像の startY 行（781–785 行）です。srcRowPtr と srcBand はそこを roi.y 行と解釈するため、上側に親画素のある ROI の演算窓がずれます。例えば y=1 の ROI と 5×5 では startY=0 なのに、親の 0 行目のために src−srcstep を参照します。 入力ポインターの親座標を startY で統一し、境界・中央バンドの双方で使ってください。
- **F3 · major — 浮動小数点のインプレース処理で q03 の ROI 幅修正が失われる**（`modules/imgproc/src/box_filter.simd.hpp:1409`） BlockSumBorderInplace に width だけを渡すため、左右とも親画像内の ROI では dx1=dx2=0 なのに、R に実画素が width 個しか入りません。BlockSumCore は width+kwidth−1 個を必要とし、右端の出力で未初期化または前の行の値を加えます。下端の親行を丸ごと保存する変更だけでは補えません。 q03 と同じ width1−dx1−dx2 を渡し、同 PR の CV_32F/CV_64F のインプレース ROI テストを維持してください。
- **F4 · major — 縦アンカーが中心でなくても融合経路を選ぶ**（`modules/imgproc/src/filter.simd.hpp:454`） 条件は anchor.x だけを検査します。例えば 5×5 で anchor=(2,0) の場合も融合経路が選ばれ、top、bottom、srcBand が k/2 を縦アンカーとして計算するので、出力が縦にずれます。 正規化済み anchor.y も kheight/2 と比較し、中心以外のアンカーを従来経路に戻してください。
- **F5 · major — 左右端と次のチャンクで別領域の列和を引き継ぐ**（`modules/imgproc/src/filter.simd.hpp:387`） ColumnSum は前回の末尾 k−1 行の和を保持し、幅が同じなら次の呼び出しで先頭の k−1 行を飛ばします。左端と右端の幅は同じため、右端の最初の出力に左端の末尾の行和が入ります。その後のチャンクにも誤差が残ります。 独立した side とチャンクの列処理を始める前に columnFilter.reset() を呼んでください。
- **F6 · major — 16S の 3×3 平均フィルターが合計をそのまま格納する**（`modules/imgproc/src/box_filter.simd.hpp:1558`） 非 NEON の scale!=1 分岐で CV_16S だけ SKIP_SCALING を指定しています。例えば全画素が 100 のとき、融合領域の結果は平均 100 の代わりに 900 になります。 APPLY_SCALING を選び、定数画像の中央で符号付き出力を確認してください。
- **F7 · major — 8U の 3×3 SIMD 平均が端数 4/9 を切り上げる**（`modules/imgproc/src/box_filter_2d.simd.hpp:250`） 丸めバイアスが 4 から 5 にずれています。9 画素の和が 4 なら (4+5)×7282 の上位 16 ビットは 1 ですが、4/9 の最近整数は 0 です。スカラー計算と一致しません。 バイアスを 4 にして、取り得る和 0～2295 を整数参照式と比較してください。
- **F8 · major — 8U の 5×5 SIMD 平均が一部の画素和で 1 大きい**（`modules/imgproc/src/box_filter_2d.simd.hpp:492`） 係数 5244 を使うと、25 画素の和が 4687 のとき floor((4687+12)×5244/131072)=188 になります。スカラー側の (4687+12)/25 の整数商は 187 です。 コメントに記載された 5243 を使い、0～6375 の和で BoxTailDiv25 と一致することを確認してください。
- **F9 · major — 融合処理が完了しても remainingInputRows() が減らない**（`modules/imgproc/src/filter.simd.hpp:460`） この早期 return は dstY だけを更新します。remainingInputRows() は endY−startY−rowCount なので、全行を渡して出力が完了しても入力全体が残っていると報告します。start/proceed を使い入力残数を見て次の呼び出しを決める利用側と整合しません。 融合経路でも消費した入力行数を状態に反映し、最終 proceed 後の入力・出力残数が両方ゼロになることを検証してください。
- **F10 · major — 親画像幅を使う退避バイト数が int であふれる**（`modules/imgproc/src/box_filter.simd.hpp:1359`） snapStep は親画像の行バイト数を int で計算し、さらに dy2*snapStep も int で評価してから確保関数に渡します。親の 1 行が 512 MiB、下端で 4 行を退避する場合、ROI 自体が細くても必要量の 2 GiB を表現できません。コピー先オフセットにも同じ乗算があります。 行幅と退避行の積・オフセットを先頭から size_t で計算し、確保とコピーで同じ検査済みの値を使ってください。
- **F11 · minor — 別出力の BlockSum にも行幅分の一時領域を二つ確保する**（`modules/imgproc/src/box_filter.simd.hpp:1357`） 従来は別出力なら主にカーネル幅分の境界バッファで済んでいました。今回 border と inplaceDst をどちらも bufWidth に比例して確保するため、横長の多チャネル浮動小数点画像で作業メモリが増えます。 別出力の境界バッファを必要な幅に限定し、立ち上がりの行では出力への書き込みを省けるか検討してください。

比較元は `q19-setto-memset`。コードの静的レビューを行い、ビルドとテストは実行していません。
