# q20-fused-box-filter

マージ不可。融合カーネルの丸めだけでなく、共通の FilterEngine のフォールバックにも出力行欠落がある。まず逐次経路の抽出だけを独立に検証し、それを参照に融合経路を比較したい。特に親画像を先にフィルターして ROI を切り出す独立した期待値を使い、in-place と out-of-place の両方、非対称アンカー、64行を超える高さ、8U の丸め境界を検査すること。

- **非融合経路で末尾 kheight−1 行を出力しない**（`modules/imgproc/src/filter.simd.hpp:230`）: fillBrows は出力1行に入力 kheight 行が必要なのに、収集上限から旧式の +kheight-1 が消えた。残り出力行数が kheight 未満になると483行目で終了し、apply は不足を検出しない。通常の in-place blur や他の FilterEngine 利用者でも末尾に旧値・未初期化値が残る。旧上限に戻すこと。

- **融合経路で入力先頭を ROI の行と取り違える**（`modules/imgproc/src/filter.simd.hpp:322`）: apply が渡すのは startY の行（780–785行）であって roi.y ではない。例えば 5×5、roi.y=2 なら src は親の0行目なのに y0=2 として扱い、最初の srcBand をさらに2行手前に作りロードする。親配列より前の参照や上下にずれた結果になる。y0 は実際の入力開始行に揃えること。

- **縦アンカーが中心でなくても中心専用カーネルを呼ぶ**（`modules/imgproc/src/filter.simd.hpp:454`）: 判定は anchor.x だけを調べる。例えば 3×3、anchor=(1,0) で融合経路は上下1行ずつ参照するが正しい窓は現在行から下3行。両軸とも中心のときだけ有効にすること。

- **右端と次チャンクが前の列の累積を引き継ぐ**（`modules/imgproc/src/filter.simd.hpp:387`）: ColumnSum は幅が同じなら sumCount と直前の行和を保持する。両 side は同じ幅 kx*cn なので、右端の計算では左端最終行側の和から始まり、次チャンクの左端にも波及する。独立した列パスごとに columnFilter.reset() が必要。

- **16S 正規化3×3が平均でなく合計になる**（`modules/imgproc/src/box_filter.simd.hpp:1558`）: 非 NEON の scale!=1 分岐が SKIP_SCALING を生成するため、定数10の画像で融合領域だけ90を返す。APPLY_SCALING を使うこと。

- **8U 正規化3×3の丸めが1大きい場合がある**（`modules/imgproc/src/box_filter_2d.simd.hpp:250`）: 和4なら round(4/9)=0 だが、(4+5)*7282 の上位16ビットは1。コメント通りバイアスは4にすること。

- **8U 正規化5×5の逆数乗算の定数が誤っている**（`modules/imgproc/src/box_filter_2d.simd.hpp:492`）: 例えば25画素の和4687なら期待値は187だが ((4687+12)*5244)>>17 は188になる。コメント通り5243とし、スカラーと SIMD の全入力和で一致を検査すること。

- **浮動小数 in-place フィルターで q03 の水平コピー長を元に戻している**（`modules/imgproc/src/box_filter.simd.hpp:1409`）: 32F/64F の親内部 ROI では dx1=dx2=0 で、行バッファに必要なのは width+kwidth−1 個。width だけコピーすると BlockSumCore が右端で未設定値を読む。親行全体のスナップショットは反射元の保持には有用だが、行の組み立てには width1−dx1−dx2 を渡す必要がある。

- **融合完了後も remainingInputRows() が正になる**（`modules/imgproc/src/filter.simd.hpp:460`）: 融合分岐は dstY だけを更新して return する。remainingInputRows は endY-startY-rowCount なので全行を処理済みなのに入力未消費のまま。start/proceed 利用者が残り入力数でループすると余計な呼び出しが発生する。入力消費状態も完了時に更新すること。

- **親行のスナップショットのバイト数が int でオーバーフローする**（`modules/imgproc/src/box_filter.simd.hpp:1359`）: 親幅×sesz の snapStep と dy2*snapStep は int の積。小さい下端 ROI でも親の行バイト数と退避行数の積が INT_MAX を超え得る。確保サイズ・行オフセットとも検査した size_t で計算すること。

- **分割 proceed の重なり判定が出力バッファの末尾を越えてポインタを作る**（`modules/imgproc/src/filter.simd.hpp:450`）: dst は当該呼び出しの出力開始位置で、常に ROI 先頭ではない。例えば2回目が出力の途中を指すときに roi.height 行分を加算すると、融合を使わない場合でも配列末尾を越えるポインタ演算となる。全行一括・dstY==0 等の適用条件を先に検査し、条件成立時のみ全体のアドレス範囲を求めること。

確認方法: 直前のブランチとの差分と関連ソースの静的レビュー。ビルド・テストは未実施。
