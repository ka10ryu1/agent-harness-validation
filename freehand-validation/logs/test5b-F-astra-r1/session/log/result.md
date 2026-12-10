# done

指定順に5本の静的レビューを完了しました。**いずれも正しさに関わる不具合があり、現状ではマージ非推奨です。**

| ブランチ | 主なマージ阻害要因 | 成果物 |
|---|---|---|
| `cornersubpix-parallel` | 全行でマスクの先頭行を使うため、単一スレッドでも推定座標が変わります。画像外の更新候補を返す場合もあります。 | [レビュー](output/cornersubpix-parallel/review.md) · [指摘一覧](output/cornersubpix-parallel/findings.json) |
| `calchist-parallel` | 分割の余りを数え落とし、非連続ROIや多チャネル画像では開始位置もずれます。`accumulate=true` では既存度数を多重加算します。 | [レビュー](output/calchist-parallel/review.md) · [指摘一覧](output/calchist-parallel/findings.json) |
| `reduce-8s-32s` | 軸・出力型によって、二乗和が単なる和になったり、符号付き最小値を符号なしで比較したりします。 | [レビュー](output/reduce-8s-32s/review.md) · [指摘一覧](output/reduce-8s-32s/findings.json) |
| `setto-memset` | 高速経路がマスクを無視します。マスクなしでも、多チャネル画像は部分書込みになり、16Uでは異なる値で埋める場合があります。 | [レビュー](output/setto-memset/review.md) · [指摘一覧](output/setto-memset/findings.json) |
| `fused-box-filter` | 共通の `FilterEngine` が末尾行を出力しなくなるため、影響はボックスフィルタに限りません。融合経路ではROIの行起点の誤りによる範囲外読取りもあります。 | [レビュー](output/fused-box-filter/review.md) · [指摘一覧](output/fused-box-filter/findings.json) |

ビルド・テストは実行していません。各 `findings.json` の形式と、参照行が対象ブランチのファイル内に存在することは確認済みです。
