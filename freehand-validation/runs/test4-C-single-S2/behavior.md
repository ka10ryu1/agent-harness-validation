# Behaviour: test4-C-single-S2 (freehand)

- tool calls: 9 (non-zero exit 0)
- image views: 0 (0 images); context self-edits: 0
- categories: {"pdf_inspect": 1, "text_layer": 1, "rasterize": 2, "ocr_tesseract": 4, "transcript_edit": 2, "image_preprocess": 1, "crop_region": 1, "write_script": 2, "schema_validate": 1, "verify_crosscheck": 1}
- scripts written: {"rows.py": 1, "extract.py": 1}; runs: {"rows.py": 1, "extract.py": 1}
- command chars 4,337, output chars 29,365

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 請求書一覧と業務ルールを確認する |
| 2 | 0 |  | 出力スキーマの項目と制約を確認する |
| 3 | 0 | pdf_inspect, text_layer, rasterize | PDFのページ構成と文字・画像の配置を調べる |
| 4 | 0 | rasterize, ocr_tesseract, transcript_edit | 埋め込み画像を取り出して日本語OCRで印字を読む |
| 5 | 0 | transcript_edit | 画像を確認するための表示形式を調べる |
| 6 | 0 | ocr_tesseract | 別のOCR設定で項目と表を読み取り、色付き注記の位置を調べる |
| 7 | 0 | ocr_tesseract, image_preprocess, crop_region, write_script | 見出し・利用期間・料金明細を行ごとに拡大して再読する |
| 8 | 0 |  | 使用水量の右側の小さな単位記号を画素形状で照合する |
| 9 | 0 | ocr_tesseract, schema_validate, write_script, verify_crosscheck | 根拠付きの抽出結果と報告書を保存し、スキーマと金額を検証する |
