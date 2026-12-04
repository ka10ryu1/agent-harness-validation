# Behaviour: test4d-F-sol-r1 (freehand)

- tool calls: 25 (non-zero exit 0)
- image views: 0 (0 images); context self-edits: 0
- categories: {"pdf_inspect": 2, "text_layer": 7, "rasterize": 4, "ocr_tesseract": 5, "transcript_edit": 2, "rotate_deskew": 3, "image_preprocess": 5, "write_script": 9, "verify_crosscheck": 7, "schema_validate": 3}
- scripts written: {"prep.py": 1, "inspect.py": 1, "refimgs.py": 1, "match.py": 1, "ocr_regions.py": 1, "extract.py": 3, "ascii.py": 1, "verify_mirror.py": 1}; runs: {"prep.py": 1, "inspect.py": 1, "refimgs.py": 1, "match.py": 1, "ocr_regions.py": 1, "extract.py": 3, "ascii.py": 1, "verify_mirror.py": 1}
- command chars 37,510, output chars 142,282

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 入力ファイルと抽出仕様を確認する |
| 2 | 0 | pdf_inspect, text_layer | 全PDFのページ数と埋め込みテキストを調べる |
| 3 | 0 | pdf_inspect, rasterize, ocr_tesseract | 画像のみのPDFを判別しローカルOCRを開始する |
| 4 | 0 |  | 代表的な帳票と総括表の印字項目を確認する |
| 5 | 0 |  | 画像帳票のOCR結果を読み、帳票の種類と項目を確認する |
| 6 | 0 | transcript_edit | 画像を確認する手順とOCRの進み具合を確認する |
| 7 | 0 | transcript_edit | 残りのOCR結果と画像表示形式を確認する |
| 8 | 0 |  | 訂正・再発行・同一契約の候補を全テキストから探す |
| 9 | 0 | text_layer | PDFの図形・注釈・画像レイヤーを調べる |
| 10 | 0 | text_layer | 代表帳票の項目と表の座標を取得する |
| 11 | 0 | text_layer, rasterize, ocr_tesseract, rotate_deskew, image_preprocess, write_script | 傾きと罫線を補正し、色付きの書き込みも調べる |
| 12 | 0 |  | 過去実績、精算、検針値の違いを含む帳票を確認する |
| 13 | 0 |  | 罫線除去後のOCRで日付・明細・備考を確認する |
| 14 | 0 | rasterize, write_script | 原本とFAX・訂正帳票を比較するため同じ解像度で準備する |
| 15 | 0 | text_layer, rasterize, rotate_deskew, image_preprocess, write_script, verify_crosscheck | 位置をそろえてFAXや複写の差分、書き込み候補を探す |
| 16 | 0 | ocr_tesseract, image_preprocess, write_script | 画像の項目と表を切り出して複数の設定で読み取る |
| 17 | 0 | schema_validate, write_script, verify_crosscheck | 印字テキストからレコード・明細・根拠を抽出する |
| 18 | 0 |  | 切り出した項目のOCR結果を設定間で照合する |
| 19 | 0 | verify_crosscheck | 電子帳票の金額と明細を照合し、複写の画素も比較する |
| 20 | 0 | rotate_deskew, image_preprocess, write_script | FAXの崩れた数字と書き込み候補を原版との位置比較で確認する |
| 21 | 0 | text_layer, image_preprocess, write_script, verify_crosscheck | FAXの識別子、対象月、使用量、金額を印字単位で原版と照合する |
| 22 | 0 | ocr_tesseract | 廃棄物明細の印字と訂正・再発行の注記を再読する |
| 23 | 0 | write_script, verify_crosscheck | 画像帳票の確認済みの値と根拠を登録し、印字の合計を検証する |
| 24 | 0 | schema_validate, write_script, verify_crosscheck | 重複・訂正・矛盾の判定を反映し、検証済みJSONを保存する |
| 25 | 0 | text_layer, ocr_tesseract, schema_validate, verify_crosscheck | 処理・要確認事項の報告書を保存し、成果物を最終検証する |
