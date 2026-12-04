# Behaviour: test4e-F-sol-r2 (freehand)

- tool calls: 21 (non-zero exit 1)
- image views: 0 (0 images); context self-edits: 0
- categories: {"pdf_inspect": 3, "text_layer": 4, "ocr_tesseract": 5, "rasterize": 3, "image_preprocess": 6, "transcript_edit": 2, "write_script": 6, "schema_validate": 2, "verify_crosscheck": 2}
- scripts written: {"align.py": 1, "crops.py": 1, "diff.py": 1, "inspect.py": 1, "match_spans.py": 1, "extract.py": 1}; runs: {"align.py": 2, "crops.py": 1, "diff.py": 1, "inspect.py": 1, "extract.py": 2}
- command chars 32,743, output chars 136,407

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 入力一覧と抽出仕様を確認する |
| 2 | 0 | pdf_inspect, text_layer, ocr_tesseract | 全PDFのページ数とテキスト層を調べる |
| 3 | 0 | pdf_inspect, rasterize | 画像PDFの解像度と各帳票の見出しを確認する |
| 4 | 0 | rasterize, ocr_tesseract, image_preprocess | 画像PDFをページ画像に変換してローカルOCRにかける |
| 5 | 0 |  | テキストPDFの主要項目と明細を比較する |
| 6 | 0 |  | 画像帳票のOCR結果と訂正注記を確認する |
| 7 | 0 | transcript_edit | 帳票上の画像・注釈と画像確認の準備を調べる |
| 8 | 0 | transcript_edit | ローカル画像を確認するための表示形式を調べる |
| 9 | 0 | pdf_inspect | 画像の濃度や色を調べ、FAXや劣化の強い帳票を特定する |
| 10 | 0 | rasterize, image_preprocess, write_script | 対応する帳票を基準に画像の傾きと位置を補正する |
| 11 | 0 | text_layer | 主要項目と表セルの座標を集めて個別読み取りに備える |
| 12 | 0 | ocr_tesseract, image_preprocess, write_script | 拠点名、日付、明細金額などをセルごとに拡大して再認識する |
| 13 | 0 |  | 全体OCRとセル単位の読み取りを照合する |
| 14 | 0 | image_preprocess, write_script | 見本と画像の余分な筆跡や色付き部分を切り分ける |
| 15 | 0 | image_preprocess, write_script | 不鮮明な顧客番号、拠点名、日付の字形を局所的に確認する |
| 16 | 0 | text_layer, write_script | FAXの主要欄と明細を元帳票候補の字形と照合する |
| 17 | 1 | schema_validate, write_script, verify_crosscheck | 帳票ごとの抽出結果と根拠を組み立て、スキーマで検証する |
| 18 | 0 |  | 名前の衝突を解消して結果JSONを生成する |
| 19 | 0 | ocr_tesseract, image_preprocess | 廃棄物の数量・単価と前月調整行の原文を再確認する |
| 20 | 0 |  | 同一契約・拠点・対象月の重複候補を漏れなく洗い出す |
| 21 | 0 | text_layer, ocr_tesseract, schema_validate, verify_crosscheck | 処理・要確認・重複除外の報告書を保存し、成果物を検証する |
