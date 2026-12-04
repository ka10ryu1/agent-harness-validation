# Behaviour: test4c-F-astra-r1 (freehand)

- tool calls: 12 (non-zero exit 0)
- image views: 2 (9 images); context self-edits: 0
- categories: {"pdf_inspect": 3, "text_layer": 2, "rasterize": 3, "ocr_tesseract": 2, "transcript_edit": 2, "write_script": 3, "schema_validate": 2, "verify_crosscheck": 4}
- scripts written: {"view.py": 1, "extract.py": 2}; runs: {"view.py": 2, "extract.py": 2}
- command chars 14,906, output chars 75,927

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 請求書の一覧と業務ルールを確認する |
| 2 | 0 |  | 出力スキーマの必須項目と型を確認する |
| 3 | 0 | pdf_inspect, text_layer | 全PDFのページ数とテキスト層を調べる |
| 4 | 0 | pdf_inspect, rasterize | 画像ページを取り出し、印字テキストの項目と表を確認する |
| 5 | 0 | ocr_tesseract | 画像のみの9帳票を日本語・英語OCRで読み取る |
| 6 | 0 | pdf_inspect, rasterize, transcript_edit | 表の列配置と、原画像を照合するための表示形式を確認する |
| 7 | 0 | transcript_edit, write_script | スキャン画像を表示し、テキスト帳票上の追記の有無も調べる |
| 8 | 0 |  | 残りのスキャン帳票で内訳、訂正、FAX表示を照合する |
| 9 | 0 | schema_validate, write_script, verify_crosscheck | 帳票ごとに見出しと値を対応付け、原文付きのレコードを作る |
| 10 | 0 | verify_crosscheck | 全帳票の識別子、使用期間、使用量、金額、明細合計を照合する |
| 11 | 0 | schema_validate, write_script, verify_crosscheck | 訂正・重複・総括と個別を判定し、保存したJSONを検証する |
| 12 | 0 | text_layer, rasterize, ocr_tesseract, verify_crosscheck | 要確認事項と判定根拠を報告書にまとめ、成果物を最終確認する |
