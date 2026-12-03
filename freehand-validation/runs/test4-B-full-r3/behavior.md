# Behaviour: test4-B-full-r3 (freehand)

- tool calls: 22 (non-zero exit 0)
- image views: 8 (13 images); context self-edits: 0
- categories: {"pdf_inspect": 2, "text_layer": 3, "rasterize": 5, "ocr_tesseract": 7, "transcript_edit": 3, "rotate_deskew": 3, "write_script": 4, "schema_validate": 2, "verify_crosscheck": 3, "image_preprocess": 1}
- scripts written: {"view.py": 1, "make.py": 1, "auditocr.py": 1, "validate.py": 1}; runs: {"view.py": 7, "make.py": 3, "auditocr.py": 2, "skew.py": 1, "validate.py": 1}
- command chars 23,182, output chars 115,553

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 入力帳票と出力仕様、業務ルールを確認する |
| 2 | 0 | pdf_inspect, text_layer | 全ページのテキストを抽出し、帳票の形式を確認する |
| 3 | 0 | text_layer, rasterize, ocr_tesseract | 画像帳票をローカルOCRにかけ、各PDFのページ構成を調べる |
| 4 | 0 |  | 画像帳票の認識結果から再確認が必要な箇所を特定する |
| 5 | 0 | transcript_edit | 画像の解像度と向きを確認する |
| 6 | 0 | rasterize, rotate_deskew, transcript_edit, write_script | 画像原本で番号、使用量、金額と注記を照合する |
| 7 | 0 |  | 残りの画像帳票の表、手書き注記、集計行を照合する |
| 8 | 0 | pdf_inspect | 照合した印字内容を、欄名と明細行の対応を保って転記する |
| 9 | 0 |  | 低解像度の水道帳票で識別番号の判読可否を再確認する |
| 10 | 0 | schema_validate, write_script, verify_crosscheck | 帳票ごとにレコードと根拠を構成し、金額とスキーマを検証する |
| 11 | 0 |  | 拠点集計の差額と、回転帳票・廃棄物明細の原文を再照合する |
| 12 | 0 |  | 画像の識別欄、対象年月と日別行を原本と突き合わせる |
| 13 | 0 |  | スキャン帳票の数字と印字値に対する手書きの影響を再確認する |
| 14 | 0 |  | 低解像度帳票と残りのスキャンで読み取り値を最終確認する |
| 15 | 0 | transcript_edit | 処理件数、対象外判定、総括・明細ページへの根拠参照を点検する |
| 16 | 0 | text_layer, rasterize, ocr_tesseract, rotate_deskew, image_preprocess, write_script | 画像原寸で傾きと罫線を除去し、番号・数量・日付を独立に再認識する |
| 17 | 0 | ocr_tesseract | 再認識結果で手入力を監査し、転記の食い違いを特定する |
| 18 | 0 | ocr_tesseract, rotate_deskew, verify_crosscheck | 傾斜の大きい明細を再読し、レコードと印字集計の一致を検査する |
| 19 | 0 |  | 要確認理由、根拠の記述、処理ページ総数を確認する |
| 20 | 0 | rasterize, ocr_tesseract | 手書き追記と正式に印字された収集期間を区別する |
| 21 | 0 | rasterize, ocr_tesseract | 注記の画像層と、対象月・請求額に対応する抜粋を確認する |
| 22 | 0 | ocr_tesseract, schema_validate, write_script, verify_crosscheck | 最終JSONを再検証し、要確認項目と確認先を報告書に保存する |
