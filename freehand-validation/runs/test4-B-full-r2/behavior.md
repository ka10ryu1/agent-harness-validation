# Behaviour: test4-B-full-r2 (freehand)

- tool calls: 8 (non-zero exit 0)
- image views: 2 (13 images); context self-edits: 0
- categories: {"text_layer": 1, "rasterize": 2, "ocr_tesseract": 2, "transcript_edit": 2, "rotate_deskew": 1, "crop_region": 1, "write_script": 2, "schema_validate": 1, "verify_crosscheck": 1}
- scripts written: {"show.py": 1, "extract.py": 1}; runs: {"show.py": 2}
- command chars 9,551, output chars 53,914

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 入力PDF一覧と抽出仕様・業務ルールを確認する |
| 2 | 0 | text_layer, rasterize, ocr_tesseract | 全帳票をテキスト化し、画像ページのローカルOCRを開始する |
| 3 | 0 |  | 文字層のある帳票について、見出し・明細・集計行を確認する |
| 4 | 0 |  | 画像帳票の初回OCR結果と処理状況を確認する |
| 5 | 0 | ocr_tesseract, transcript_edit | 原画像の解像度を調べ、OCRをページごとに実行する |
| 6 | 0 | rasterize, rotate_deskew, crop_region, transcript_edit, write_script | 低解像度ページと追記を含む帳票を画像で照合する |
| 7 | 0 |  | 残りの画像帳票で印字値・注記・複数ページの対応を確認する |
| 8 | 0 | schema_validate, write_script, verify_crosscheck | 画像で確認した値と根拠を対応づけ、明細の転記処理を作成する |
