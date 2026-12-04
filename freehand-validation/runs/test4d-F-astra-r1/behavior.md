# Behaviour: test4d-F-astra-r1 (freehand)

- tool calls: 18 (non-zero exit 0)
- image views: 0 (0 images); context self-edits: 0
- categories: {"pdf_inspect": 3, "text_layer": 2, "rasterize": 5, "ocr_tesseract": 5, "transcript_edit": 1, "rotate_deskew": 1, "image_preprocess": 1, "write_script": 5, "schema_validate": 3, "verify_crosscheck": 4}
- scripts written: {"clean.py": 1, "rows.py": 1, "build.py": 3}; runs: {"clean.py": 1, "rows.py": 1, "build.py": 3}
- command chars 23,253, output chars 100,967

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 請求書一覧と抽出仕様・業務ルールを確認する |
| 2 | 0 | pdf_inspect, text_layer | 全ページのテキスト層を抽出し帳票形式を分類する |
| 3 | None | pdf_inspect, rasterize, ocr_tesseract | 画像の解像度と代表帳票の項目配置を確認する |
| 4 | 0 | rasterize, ocr_tesseract | 画像帳票のOCRを開始し代表的な抽出テキストを読む |
| 5 | 0 |  | 訂正・再発行・総括明細の記載とOCR結果を突き合わせる |
| 6 | 0 |  | スキャン帳票の一覧と繰越・精算などの注記を確認する |
| 7 | 0 | rasterize, transcript_edit | 画像化が必要なページと注釈の有無を調べる |
| 8 | 0 | ocr_tesseract, rotate_deskew, image_preprocess, write_script | 傾き補正と罫線除去を行い明細・指針欄を再認識する |
| 9 | 0 |  | 補正後の全スキャン帳票の行・値・備考を確認する |
| 10 | 0 | pdf_inspect, text_layer, rasterize | 検針指針の連続性と明細欄の座標を調べる |
| 11 | 0 | ocr_tesseract, write_script | 表の金額列を行単位で再読し日本語・英数字OCRを比較する |
| 12 | 0 |  | 旧版との照合値・税行とページ下部の追加記載を点検する |
| 13 | 0 |  | 識別番号・拠点名・検針期間と総括表の未対応行を再確認する |
| 14 | 0 | schema_validate, write_script, verify_crosscheck | テキスト帳票の項目と明細を原文に紐付けて構造化する |
| 15 | 0 | rasterize | 写真・FAXの版面を原票と位置合わせし同一性を検証する |
| 16 | 0 | write_script, verify_crosscheck | スキャン帳票の確認済み転記を統合し各内訳の合計を照合する |
| 17 | 0 | schema_validate, write_script, verify_crosscheck | 帳票間の訂正・重複・矛盾を判定しスキーマ検証後にJSONを保存する |
| 18 | 0 | ocr_tesseract, schema_validate, verify_crosscheck | 要確認の照会事項と採否の根拠を報告書にまとめ成果物を最終検証する |
