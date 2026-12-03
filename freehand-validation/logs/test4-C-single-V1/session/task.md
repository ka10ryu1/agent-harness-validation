<context>
<environment>
cwd: /work
os: Linux 6.18.58.1-microsoft-standard-WSL2 (x86_64)
shell: sh (commands run in bash -lc)
date: 2026-12-04
</environment>
</context>

inputディレクトリ内の請求書PDFを解析し、specディレクトリ内のJSON Schemaおよび業務ルールに従ってデータを抽出してください。

PDFの前処理、テキスト抽出、画像認識、スクリプト作成、検証方法は任せます。

帳票に記載されていない値を推測で補完してはいけません。各抽出値には、根拠となるページ番号と原文を付与してください。

読み取りが困難な項目は無理に確定せず、要確認として出力してください。

抽出結果をoutput/results.jsonに保存し、処理方法、要確認項目、未解決課題をoutput/report.mdに記録してください。

## 作業環境

- `input/`：請求書 PDF（読み取り専用）
- `spec/invoice_extraction.schema.json`：出力の JSON Schema
- `spec/business_rules.md`：業務ルール（項目の定義・ステータスの判定基準）
- `output/`：成果物の保存先（作業用のファイルは作業ディレクトリ内に自由に作成してよい）

利用できるローカルのツール（インストール済み。使うかどうか・使い方は任意）：

- Python 3.12：PyMuPDF（`fitz`）、Pillow、OpenCV（`cv2`, headless）、NumPy、pytesseract、jsonschema
- Poppler：`pdftotext`, `pdftoppm`, `pdfimages`, `pdfinfo`, `pdffonts` など
- Tesseract OCR 5.5（言語データ：`jpn`, `jpn_vert`, `eng`, `osd`）

PDF・画像・抽出内容を外部の OCR サービスや Web API に送信しないでください（ローカルでの処理のみ）。
