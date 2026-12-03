# Behaviour: test4-C-single-H2 (freehand)

- tool calls: 6 (non-zero exit 1)
- image views: 1 (1 images); context self-edits: 0
- categories: {"pdf_inspect": 1, "text_layer": 1, "rasterize": 2, "ocr_tesseract": 2, "transcript_edit": 3, "schema_validate": 1, "verify_crosscheck": 1}
- scripts written: {}; runs: {}
- command chars 3,443, output chars 24,788

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 入力ファイルと抽出仕様を確認する |
| 2 | 2 | pdf_inspect, text_layer, rasterize | PDFのページ構成とテキスト層を確認する |
| 3 | 0 | rasterize, ocr_tesseract, transcript_edit | 埋め込み画像を取り出し日本語OCRで読み取る |
| 4 | 0 | transcript_edit | 原票画像の表示準備を確認する |
| 5 | 0 | transcript_edit | 請求書画像で印字と手書き注記を照合する |
| 6 | 0 | ocr_tesseract, schema_validate, verify_crosscheck | 根拠付きの抽出結果と報告書を保存し、形式と金額を検証する |
