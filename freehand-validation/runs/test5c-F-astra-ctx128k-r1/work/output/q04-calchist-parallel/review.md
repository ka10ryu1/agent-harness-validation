# q04-calchist-parallel

マージ不可。スレッド専用のビンに足す方式は妥当だが、逐次版との等価性が分割範囲・先頭ポインタ・初期値のそれぞれで崩れている。並列経路を通す大きさでマスクあり、非連続、複数チャンネル、accumulate の参照比較が必要。

- **分割数で割り切れない端数を集計しない**（`modules/imgproc/src/histogram.cpp:993`）: 開始位置だけ比例配分して長さを切り捨てている。全区間長が floor(splitDim/nstripes)*nstripes にしかならない。end に (s+1)*splitDim/nstripes を64ビットで使うこと。

- **ROI のストライプ開始行が前にずれる**（`modules/imgproc/src/histogram.cpp:1004`）: histPrepareImages が deltas[2*i+1] に保存した行末の余白を足していない。非連続入力の2本目以降は ROI 外や前の行を数える。(width*deltas[2*i]+deltas[2*i+1])*esz1 が必要。

- **連続多チャンネル画像で別の成分を数える**（`modules/imgproc/src/histogram.cpp:1014`）: 平坦化された画像で start は画素数だがオフセットは成分数としている。チャンネルごとのポインタを start*deltas[2*i]*esz1 バイト進めること。

- **累積ヒストグラムの既存値をストライプ数だけ余計に加算する**（`modules/imgproc/src/histogram.cpp:1020`）: accumulate=true なら hist は旧カウントを含む。各 clone から始めた局所和を元の hist に足すので、新規カウントがゼロのマスクでも旧値が増える。局所カウンタをゼロで作ること。

確認方法: 直前のブランチとの差分と関連ソースの静的レビュー。ビルド・テストは未実施。
