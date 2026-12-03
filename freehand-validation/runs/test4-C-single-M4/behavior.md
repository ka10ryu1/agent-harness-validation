# Behaviour: test4-C-single-M4 (freehand)

- tool calls: 4 (non-zero exit 0)
- image views: 0 (0 images); context self-edits: 0
- categories: {"pdf_inspect": 1, "text_layer": 2, "rasterize": 1, "schema_validate": 1, "write_script": 1, "verify_crosscheck": 1}
- scripts written: {"extract.py": 1}; runs: {"extract.py": 1}
- command chars 4,232, output chars 27,109

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 入力ファイルとスキーマ、業務ルールを確認する |
| 2 | 0 | pdf_inspect, text_layer, rasterize | ページ数、印字テキスト、画像の有無を調べる |
| 3 | 0 |  | 各ページの注釈と罫線以外の描画を確認する |
| 4 | 0 | text_layer, schema_validate, write_script, verify_crosscheck | 契約別に抽出し、金額・原文・スキーマを検証して成果物を保存する |
