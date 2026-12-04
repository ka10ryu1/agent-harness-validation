# Behaviour: test4e-F-astra-r1 (freehand)

- tool calls: 7 (non-zero exit 0)
- image views: 2 (12 images); context self-edits: 0
- categories: {"text_layer": 2, "pdf_inspect": 1, "rasterize": 2, "ocr_tesseract": 1, "transcript_edit": 3, "write_script": 2}
- scripts written: {"view.py": 1, "show.py": 1, "img.py": 1}; runs: {"view.py": 1, "show.py": 1, "img.py": 2}
- command chars 2,512, output chars 69,383

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 請求書一覧と出力仕様・判定基準を確認する |
| 2 | 0 | text_layer | 全PDFのテキスト層と帳票形式を調べる |
| 3 | 0 | pdf_inspect, rasterize | 印字内容と画像化されたページの寸法を確認する |
| 4 | 0 | text_layer, rasterize, ocr_tesseract, transcript_edit, write_script | 画像ページをローカルOCRにかけ、注釈とページ構成を調べる |
| 5 | 0 | transcript_edit | OCRの読み取り結果を帳票ごとに確認する |
| 6 | 0 | transcript_edit, write_script | 画像帳票の上段と明細を拡大して照合する |
| 7 | 0 |  | FAXを含む残りの画像帳票と総括・明細の列を確認する |
