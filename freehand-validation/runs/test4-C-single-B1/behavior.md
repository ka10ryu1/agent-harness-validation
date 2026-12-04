# Behaviour: test4-C-single-B1 (freehand)

- tool calls: 3 (non-zero exit 0)
- image views: 0 (0 images); context self-edits: 0
- categories: {"pdf_inspect": 1, "text_layer": 2, "rasterize": 1, "schema_validate": 1, "verify_crosscheck": 1}
- scripts written: {}; runs: {}
- command chars 1,794, output chars 23,306

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 請求書の一覧と抽出仕様を確認する |
| 2 | 0 | pdf_inspect, text_layer, rasterize | 各ページの印字内容と画像・注釈の有無を確認する |
| 3 | 0 | text_layer, schema_validate, verify_crosscheck | 対象外の判定と根拠を保存し、スキーマ適合を検証する |
