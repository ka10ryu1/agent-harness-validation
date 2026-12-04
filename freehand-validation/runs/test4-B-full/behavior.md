# Behaviour: test4-B-full (freehand)

- tool calls: 11 (non-zero exit 0)
- image views: 3 (13 images); context self-edits: 0
- categories: {"pdf_inspect": 1, "text_layer": 2, "transcript_edit": 2, "rasterize": 1, "write_script": 4, "ocr_tesseract": 1, "orientation_osd": 1, "rotate_deskew": 1, "schema_validate": 2, "verify_crosscheck": 4}
- scripts written: {"img.py": 1, "view.py": 1, "scan.py": 1, "extract.py": 1, "check.py": 1}; runs: {"img.py": 1, "view.py": 3, "extract.py": 2, "check.py": 2}
- command chars 18,414, output chars 82,897

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 入力帳票、業務ルール、出力仕様を確認する |
| 2 | 0 | pdf_inspect, text_layer | 全ページの文字層を抽出し、帳票の構成を調べる |
| 3 | 0 | transcript_edit | 画像の解像度、回転、ページ別明細の構造を確認する |
| 4 | 0 | rasterize, transcript_edit, write_script | 画像帳票と文字層に重なる注記をページごとに確認する |
| 5 | 0 | ocr_tesseract, orientation_osd | 残りの画像帳票を読み取り、横向きページの回転方向を調べる |
| 6 | 0 | rotate_deskew | 横向きの帳票を正立させ、印字欄を確認する |
| 7 | 0 | write_script | 画像帳票の印字値、表見出し、明細行をページ別に転記する |
| 8 | 0 | schema_validate, write_script, verify_crosscheck | 帳票別に値と根拠を構造化し、明細の照合とスキーマ検証を行う |
| 9 | 0 | verify_crosscheck | 根拠原文、利用期間、年間・拠点別の集計結果を点検する |
| 10 | 0 | text_layer, schema_validate, write_script, verify_crosscheck | 入力との一対一対応、根拠ページ、日付、集計値を検証する |
| 11 | 0 | verify_crosscheck | 収集量の差異を記録し、最終検証結果と確認事項を報告書に保存する |
