# Behaviour: test4b-F-sol-r1 (freehand)

- tool calls: 24 (non-zero exit 0)
- image views: 0 (0 images); context self-edits: 0
- categories: {"pdf_inspect": 3, "text_layer": 2, "rasterize": 3, "ocr_tesseract": 5, "image_preprocess": 5, "write_script": 9, "transcript_edit": 1, "rotate_deskew": 4, "schema_validate": 2, "verify_crosscheck": 4}
- scripts written: {"ocr.py": 1, "preprocess.py": 1, "build.py": 1, "maps.py": 1, "refine.py": 1, "readzone.py": 1, "crops.py": 1, "scans.py": 1, "finalize.py": 1}; runs: {"ocr.py": 1, "preprocess.py": 1, "build.py": 1, "maps.py": 2, "refine.py": 1, "readzone.py": 14, "crops.py": 1, "finalize.py": 1}
- command chars 42,008, output chars 249,033

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 請求書の一覧、業務ルール、出力スキーマを確認する |
| 2 | 0 | pdf_inspect, text_layer | 全PDFのページ数を調べ、埋め込み文字を抽出する |
| 3 | 0 | rasterize, ocr_tesseract, image_preprocess, write_script | 画像PDFをローカルで描画し、2方式のOCRを実行する |
| 4 | 0 | transcript_edit | OCRの進捗とローカル画像を確認する方法を調べる |
| 5 | 0 |  | 画像PDFのOCR結果から帳票の構成と印字項目を確認する |
| 6 | 0 | pdf_inspect, rasterize | 埋め込み画像の解像度・形式とOCR結果の有無を確認する |
| 7 | 0 | rasterize, ocr_tesseract, rotate_deskew, image_preprocess, write_script | 傾き、色付き注記、罫線を補正してOCRをやり直す |
| 8 | 0 | schema_validate, write_script, verify_crosscheck | テキストPDFを構造化し、請求額と明細の対応を集計する |
| 9 | 0 |  | 補正後のOCRから不足していた項目と明細行を読み取る |
| 10 | 0 | rotate_deskew, write_script | 文字・罫線・色付き注記の位置をローカルで調べる |
| 11 | 0 | ocr_tesseract, rotate_deskew, image_preprocess, write_script | 表の罫線を抑え、上下逆のページを回転して再認識する |
| 12 | 0 | verify_crosscheck | 集計値を照合し、補正画像から読めた値を確認する |
| 13 | 0 |  | 金額・識別子を別のOCR結果と照合し、注記の色を確認する |
| 14 | 0 | rotate_deskew, image_preprocess, write_script | OCRの座標を確認し、欠けた欄や手書きの付近を特定する |
| 15 | 0 |  | 印字と手書きが重なる箇所や、誤認識しやすい数値を確認する |
| 16 | 0 | ocr_tesseract, image_preprocess, write_script | 判読が難しい欄を切り出し、言語設定と濃淡を変えて照合する |
| 17 | 0 |  | 切り出した欄を比較して、確定できる印字と保留すべき項目を分ける |
| 18 | 0 |  | 数量と金額の整合を測り、空欄や誤認識した数字を確認する |
| 19 | 0 |  | FAXの明細行を順に確認し、集計ラベルと注記の位置を読み分ける |
| 20 | 0 |  | 金額欄に重なる印影とFAXで途切れた明細の数字を確認する |
| 21 | 0 | write_script, verify_crosscheck | 画像PDFの転記を構造化し、各レコードの請求額と明細を照合する |
| 22 | 0 |  | 読み取りが揺れた日付・番号を再照合し、未確認の注記の有無を調べる |
| 23 | 0 |  | 手書きの回付・処理済み注記と、印字を変える訂正とを区別する |
| 24 | 0 | pdf_inspect, text_layer, ocr_tesseract, schema_validate, write_script, verify_crosscheck | 成果物を保存し、スキーマ・根拠・請求額の検証結果を記録する |
