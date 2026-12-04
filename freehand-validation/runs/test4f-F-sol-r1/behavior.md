# Behaviour: test4f-F-sol-r1 (freehand)

- tool calls: 28 (non-zero exit 1)
- image views: 0 (0 images); context self-edits: 0
- categories: {"text_layer": 4, "rasterize": 3, "ocr_tesseract": 7, "image_preprocess": 8, "write_script": 8, "transcript_edit": 1, "rotate_deskew": 2, "verify_crosscheck": 3, "schema_validate": 1}
- scripts written: {"ocr_run.py": 1, "align.py": 1, "extract.py": 1, "cells.py": 1, "inspect.py": 1, "compare.py": 1, "scans.py": 1, "finalize.py": 1}; runs: {"ocr_run.py": 1, "align.py": 1, "extract.py": 1, "cells.py": 1, "align_p.py": 2, "inspect_cells.py": 3, "compare.py": 1, "scans.py": 1, "finalize.py": 1}
- command chars 50,181, output chars 229,156

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 入力ファイルと抽出仕様を確認する |
| 2 | 0 | text_layer | PDF全件のページ構成とテキスト層を調べる |
| 3 | 0 | rasterize, ocr_tesseract, image_preprocess, write_script | 画像OCRを開始し、代表的な帳票の配置を確認する |
| 4 | 0 | text_layer | 訂正・隔月表示と注記のある帳票を洗い出す |
| 5 | 0 |  | 画像PDFのOCR結果から帳票形式と注記を確認する |
| 6 | 0 | transcript_edit | 画像の寸法と複数拠点・Web明細の項目を確認する |
| 7 | 0 |  | 画像の文字位置と照合用の請求書番号を確認する |
| 8 | 0 | text_layer | OCRの領域分割に使う帳票上の座標を調べる |
| 9 | 0 | rasterize, rotate_deskew, image_preprocess, write_script | OCR画像を基準帳票の座標に合わせる |
| 10 | 0 | write_script, verify_crosscheck | 印字PDFから項目・料金明細・集計行を抽出する |
| 11 | 0 | image_preprocess | 画像内の筆記や押印を色と座標で探す |
| 12 | 0 | ocr_tesseract, image_preprocess, write_script | 画像の項目別OCRを実行し、印字帳票間の重複候補を照合する |
| 13 | 0 |  | 項目別OCRの読み取り結果を前処理間で比較する |
| 14 | 0 |  | 斜め撮影画像の座標と追加の照合候補を調べる |
| 15 | None | ocr_tesseract, rotate_deskew, image_preprocess | 斜め撮影画像の遠近を補正して再読取する |
| 16 | 0 |  | 残りの画像帳票から項目と明細の認識候補を確認する |
| 17 | 0 | ocr_tesseract | 遠近補正をやり直し、対象月と請求番号を突き合わせる |
| 18 | 0 |  | 同一番号の原本と画像帳票で相違する可能性のある欄を確認する |
| 19 | 0 | ocr_tesseract | 画像補正の進行状況を確認する |
| 20 | 2 | rasterize, ocr_tesseract, image_preprocess, write_script | 不鮮明な数字と日付を欄ごとに再認識する |
| 21 | 0 |  | 再認識結果と訂正前後・複写候補の印字内容を確認する |
| 22 | None |  | FAXの日付を文字形状まで比較し、斜め撮影画像の再読取を確認する |
| 23 | 0 |  | 再認識で確定できた値と候補が残る値を整理する |
| 24 | None | image_preprocess, write_script | 複写候補の印字と画像劣化を画素比較で区別する |
| 25 | 0 | write_script, verify_crosscheck | 画像の確認済み転記をデータ化し、全帳票を請求単位で照合する |
| 26 | 0 |  | 旧番号が未収録の訂正版と、拠点別金額の不一致を確認する |
| 27 | 0 | image_preprocess | 斜め撮影画像の色成分から押印や筆記の候補を再点検する |
| 28 | 0 | text_layer, ocr_tesseract, schema_validate, write_script, verify_crosscheck | 重複と矛盾を反映し、最終JSONと検証レポートを保存する |
