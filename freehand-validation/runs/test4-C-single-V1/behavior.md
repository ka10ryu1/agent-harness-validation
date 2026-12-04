# Behaviour: test4-C-single-V1 (freehand)

- tool calls: 4 (non-zero exit 0)
- image views: 0 (0 images); context self-edits: 0
- categories: {"pdf_inspect": 1, "text_layer": 3, "rasterize": 1, "schema_validate": 1, "verify_crosscheck": 1}
- scripts written: {}; runs: {}
- command chars 2,802, output chars 27,176

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 請求書一覧と抽出・検証仕様を確認する |
| 2 | 0 | pdf_inspect, text_layer, rasterize | ページ構成、印字テキスト、埋め込み画像を調べる |
| 3 | 0 | text_layer | 別の抽出器で原文と注釈・図形の有無を照合する |
| 4 | 0 | text_layer, schema_validate, verify_crosscheck | 根拠付きの抽出結果を保存し、原文・金額・スキーマの検証結果を記録する |
