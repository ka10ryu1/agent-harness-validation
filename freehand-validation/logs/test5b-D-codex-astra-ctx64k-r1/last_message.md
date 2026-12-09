5 本を指定順にレビューし、**すべて修正までマージ保留**と判断しました。各ブランチで、通常の呼び出しでも結果が変わる不具合を確認しました。

| ブランチ | 主なマージ阻害要因 | 成果物 |
|---|---|---|
| `cornersubpix-parallel` | 重みマスクの先頭行を全行に使うため、コーナーの推定座標が変わります。画像外の更新候補も採用されます。 | [レビュー](/work/output/cornersubpix-parallel/review.md) · [指摘7件](/work/output/cornersubpix-parallel/findings.json) |
| `calchist-parallel` | 分割の余りの画素が集計されません。`accumulate=true` では既存の度数を重複加算します。 | [レビュー](/work/output/calchist-parallel/review.md) · [指摘6件](/work/output/calchist-parallel/findings.json) |
| `reduce-8s-32s` | 8S→32F の行方向の二乗和が通常の和になります。`[-3, 2]` の結果は期待値 `13` に対して `-1` です。 | [レビュー](/work/output/reduce-8s-32s/review.md) · [指摘7件](/work/output/reduce-8s-32s/findings.json) |
| `setto-memset` | `CV_8UC3` の充填が全バイト数の 3 分の 1 で止まります。マスクで除外した画素も上書きされます。 | [レビュー](/work/output/setto-memset/review.md) · [指摘5件](/work/output/setto-memset/findings.json) |
| `fused-box-filter` | 共通のフィルタ処理で、高さ 3 のカーネルなら出力末尾の 2 行が書かれません。融合経路には、ROI の位置によって親画像の先頭より前を読む不具合もあります。 | [レビュー](/work/output/fused-box-filter/review.md) · [指摘14件](/work/output/fused-box-filter/findings.json) |

全 39 件について、JSON が指定スキーマに適合することと、参照行が各ブランチの該当コードを指すことを確認しました。レビューはリポジトリ内のコードの静的調査に基づき、ビルド・テスト・性能計測は実施していません。