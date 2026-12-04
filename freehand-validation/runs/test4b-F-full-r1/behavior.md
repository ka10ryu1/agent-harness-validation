# Behaviour: test4b-F-full-r1 (freehand)

- tool calls: 13 (non-zero exit 0)
- image views: 6 (19 images); context self-edits: 0
- categories: {"text_layer": 2, "rasterize": 1, "image_preprocess": 3, "transcript_edit": 2, "write_script": 7, "ocr_tesseract": 3, "crop_region": 3, "rotate_deskew": 1, "schema_validate": 2, "verify_crosscheck": 3}
- scripts written: {"img.py": 1, "show.py": 1, "view.py": 1, "crop.py": 1, "build.py": 4}; runs: {"img.py": 1, "show.py": 1, "view.py": 6, "crop.py": 1, "build.py": 1}
- command chars 21,290, output chars 65,390

| # | exit | categories | description / command |
|---:|---|---|---|
| 1 | 0 |  | 入力ファイルと抽出規則・スキーマを確認する |
| 2 | 0 | text_layer | 全ページの構成を調べ、表の配置を保って文字を抽出する |
| 3 | 0 | rasterize, image_preprocess, transcript_edit, write_script | 画像ページを取り出し、向きと帳票配置の確認用一覧を作る |
| 4 | 0 | transcript_edit, write_script | 画像一覧で印刷面・傾き・書き込みを確認する |
| 5 | None | ocr_tesseract | 画像ページの日本語と数字をローカルOCRで読み取る |
| 6 | 0 | ocr_tesseract, image_preprocess, crop_region, write_script | 主要な印字欄を切り出し、電気・水道の数値と原文を照合する |
| 7 | 0 | write_script | 薄い印字や付箋・押印のある請求欄を拡大して確認する |
| 8 | 0 | write_script | 複数ページの廃棄物・水道帳票で行の続きと物件別合計を確認する |
| 9 | 0 | rotate_deskew, crop_region | 逆さの明細を回転し、横長の一覧表とともに列見出しを確認する |
| 10 | 0 | write_script | 画像表の施設別データと日別収集明細をページ根拠付きで組み立てる |
| 11 | 0 | schema_validate, write_script, verify_crosscheck | 全帳票を統合し、明細合計・根拠ページ・スキーマ適合性を検証する |
| 12 | 0 | image_preprocess, crop_region, verify_crosscheck | 集計行と各レコードを突合し、細字の拠点名と集計ラベルを再確認する |
| 13 | 0 | text_layer, ocr_tesseract, schema_validate, verify_crosscheck | 要確認理由と検証結果を報告書に記録し、保存済み成果物を再検証する |
