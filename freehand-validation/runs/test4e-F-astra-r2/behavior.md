# Behaviour: test4e-F-astra-r2 (freehand)

- tool calls: 13 (non-zero exit 0)
- image views: 2 (12 images); context self-edits: 0
- categories: {"text_layer": 3, "rasterize": 1, "ocr_tesseract": 2, "transcript_edit": 2, "image_preprocess": 1, "write_script": 3, "schema_validate": 3, "verify_crosscheck": 3}
- scripts written: {"view.py": 1, "extract.py": 2}; runs: {"view.py": 2, "extract.py": 2}
- command chars 17,695, output chars 109,309

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 入力PDF、抽出ルール、出力スキーマを確認する |
| 2 | 0 | text_layer | 各帳票のページ構成とテキスト層・画像を調べる |
| 3 | 0 |  | 印字テキストを帳票別に読み、表の構成と訂正欄を確認する |
| 4 | 0 | text_layer, rasterize, ocr_tesseract | スキャン画像を取り出し、日本語・英語OCRで一次転記する |
| 5 | 0 |  | OCR結果と各帳票の例外表記を照合する |
| 6 | 0 | transcript_edit | 確認用の画像表示方法と判定基準を確認する |
| 7 | 0 | image_preprocess, transcript_edit, write_script | スキャン6件の原画像で数値と明細表を確認する |
| 8 | 0 |  | 残りのスキャン6件で期間・金額・FAX本文を確認する |
| 9 | 0 |  | 総括・個別明細・訂正・再発行の対応関係を調べる |
| 10 | 0 | schema_validate, write_script, verify_crosscheck | テキスト帳票を帳票別・拠点別に抽出し、印字箇所を紐付ける |
| 11 | 0 | schema_validate, write_script, verify_crosscheck | 画像帳票の転記を統合し、金額・根拠・スキーマを検証する |
| 12 | 0 | text_layer | 抽出件数、明細の項目対応、任意項目の扱いを点検する |
| 13 | 0 | ocr_tesseract, schema_validate, verify_crosscheck | 要確認理由と版の対応を報告書にまとめ、保存済み成果物を再検証する |
