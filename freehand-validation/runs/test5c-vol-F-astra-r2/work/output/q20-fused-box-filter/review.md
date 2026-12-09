# q20-fused-box-filter

マージ保留。q03 で取りこぼした反射元を親行の退避で保持し、小さい ROI を独立な参照値と比較する点はよい。一方、融合経路には処理済み行数の不整合と、境界・内部で異なる数値結果がある。q16 が変更した stateless タイル分割とは別の proceed 経路なので、両者を区別して検証したい。

- **全行を処理しても remainingInputRows() が減らない** (`modules/imgproc/src/filter.simd.hpp:469`) — 融合経路は dstY のみを進めて return する。remainingInputRows() は endY-startY-rowCount なので全入力を一度に渡した後にも未処理行があると報告する。start/proceed を使う呼び出し元が入力を二度渡し得る。入力と出力の両方の終了状態を更新して検査する。
- **ストリーム途中の出力ポインタに全高分のオフセットを加える** (`modules/imgproc/src/filter.simd.hpp:451`) — proceed を分割して呼ぶと dst は既に出力済み行の先にある。そこから roi.height 行先の dstEnd を作ると配列末尾より先のポインタ演算になり未定義。しかも融合候補でないフィルタでも無条件に評価する。初回・全入力などの条件を先に確認し、必要な場合だけ有効な範囲同士を比較する。
- **32S の平均が境界と内部で異なる** (`modules/imgproc/src/box_filter_2d.simd.hpp:21`) — 例えば CV_32SC1 の全画素が 16777217、3×3 正規化、十分広い画像では和は int に収まる。それでも内部の SIMD は float 変換と乗算で 16777218 になり得る一方、左右の幅 1 の columnFilter は double の scalarRow で 16777217 になる。in-place の分離経路とも一致しない。整数丸めまたは double で統一し、2^24 前後を検査する。
- **底辺スナップショットのサイズ積を int で計算する** (`modules/imgproc/src/box_filter.simd.hpp:1355`) — 小さい ROI でも snapStep は親幅×画素バイト数で、さらに dy2*snapStep を int で乗算してから allocate に渡す。例えば親の 1 行が 1 GiB 超で dy2=4 なら過小確保・行オフセットのオーバーフローが起こり得る。srcLeft、行長、割当て長、コピーのオフセットを検査付き size_t にする。
- **符号付きの負の和を unsigned としてパックする** (`modules/imgproc/src/box_filter.simd.hpp:711`) — 16S の負画像を 8U/16U に出力する分離経路では、負値のビットを u32 と解釈すると巨大な正数として上限に飽和する。scalarRow の saturate_cast は 0 を返す。この誤りは旧特殊化から共有ヘルパーに持ち込まれている。符号付きから符号なしへの飽和パックを使い、SIMD と端数を同じ入力で比較したい。

確認方法：直前のブランチとの差分と関連実装の静的レビュー。ビルド・テストは未実施。
