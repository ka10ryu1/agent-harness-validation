# q02-pyrmeanshift-parallel

修正後にマージ。独立した入出力なら画素ごとの計算は行で分割可能だが、入力のスナップショットを作る条件が狭い。

- **開始位置が異なる重複 ROI が並列処理で競合する** (`modules/imgproc/src/segmentation.cpp:348`) — 同じ親画像から一行ずらした同サイズの二つの ROI では data が異なるため入力をコピーしない。level 0 で一方の行への書き込みが他のワーカーの近傍読み取りに重なり得る。重なる可能性があれば入力を退避し、非重複の参照結果と比較するテストを追加したい。
- **分割の閾値が処理中の階層サイズを見ていない** (`modules/imgproc/src/segmentation.cpp:407`) — 元画像が VGA 以上だとピラミッド上部のごく小さい画像にも自動分割を要求する。小画像の並列化を避けるのが目的なら各 level の画素数で決めるべき。
- **in-place ROI のコピーで pyrDown の親画像情報を失う** (`modules/imgproc/src/segmentation.cpp:351`) — max_level>0 の最初の pyrDown は非 isolated な submatrix なら cv_hal_pyrdown_offset に親の余白を渡す。copyTo した単独画像ではこの分岐を通らず、オフセット対応 HAL で親画像を読む out-of-place 版と境界の結果が変わり得る。上位層は退避前の src0 から作り、書き込みと重なる level 0 の近傍走査にのみコピーを使うのがよい。

確認方法：直前のブランチとの差分と関連実装の静的レビュー。ビルド・テストは未実施。
