# done

指定順に5本の静的レビューを完了しました。**5本とも、正しさに関わる不具合があるため、修正前のマージは推奨しません。**

| ブランチ | 指摘数 | 主なマージ阻害要因 | 成果物 |
|---|---:|---|---|
| `cornersubpix-parallel` | 5 | 窓の全行に先頭行の重みを適用し、コーナー座標の計算結果が変わる | [レビュー](output/cornersubpix-parallel/review.md)・[JSON](output/cornersubpix-parallel/findings.json) |
| `calchist-parallel` | 5 | 分割時に画素を数え落とし、多チャンネル画像では別の要素を読む。`accumulate=true` では既存値も重複加算する | [レビュー](output/calchist-parallel/review.md)・[JSON](output/calchist-parallel/findings.json) |
| `reduce-8s-32s` | 7 | `8S` の `MIN` が符号なし順で比較されるほか、型と軸によって `SUM2` が正しい二乗和にならない | [レビュー](output/reduce-8s-32s/review.md)・[JSON](output/reduce-8s-32s/findings.json) |
| `setto-memset` | 4 | マスクで未選択の画素まで変更する。さらに `16U` のバイト判定と多チャンネル画像の書き込み長が誤っている | [レビュー](output/setto-memset/review.md)・[JSON](output/setto-memset/findings.json) |
| `fused-box-filter` | 12 | 共通の非融合経路が下端の行を出力しない。融合経路でも親画像内のROIの入力行がずれ、画像先頭より前を読む場合がある | [レビュー](output/fused-box-filter/review.md)・[JSON](output/fused-box-filter/findings.json) |

各指摘の行番号は対象ブランチ上で確認しました。レビューはリポジトリ内のコードに基づくもので、ビルド・テスト・性能測定は実行していません。
