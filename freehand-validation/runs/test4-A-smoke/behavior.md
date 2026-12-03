# Behaviour: test4-A-smoke (freehand)

- tool calls: 7 (non-zero exit 1)
- image views: 1 (2 images); context self-edits: 0
- categories: {"pdf_inspect": 1, "text_layer": 1, "rasterize": 2, "ocr_tesseract": 1, "transcript_edit": 2, "crop_region": 1, "schema_validate": 2, "write_script": 1, "verify_crosscheck": 2}
- scripts written: {"extract.py": 1}; runs: {"extract.py": 2}
- command chars 8,266, output chars 34,711

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 請求書の一覧と抽出仕様・業務ルールを確認する |
| 2 | 0 | pdf_inspect, text_layer, rasterize | 各PDFのページ構成・画像・配置付きテキストを調べる |
| 3 | 0 | rasterize, ocr_tesseract, transcript_edit | 画像帳票から日本語と数字をローカルOCRで読み取る |
| 4 | 0 | crop_region, transcript_edit | 画像帳票の印字と手書き注記を見比べるため表示する |
| 5 | 1 | schema_validate, write_script, verify_crosscheck | 印字値とページ根拠を構造化し、スキーマ・明細合計・集計行を検証する |
| 6 | 0 |  | 左右に並ぶ欄の見出しと値を分けて照合し、結果を保存する |
| 7 | 0 | schema_validate, verify_crosscheck | 処理報告と未解決項目を記録し、保存済みJSONを再検証する |
