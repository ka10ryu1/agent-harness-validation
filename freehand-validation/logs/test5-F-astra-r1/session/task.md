<context>
<environment>
cwd: /work
os: Linux 6.18.58.1-microsoft-standard-WSL2 (x86_64)
shell: sh (commands run in bash -lc)
date: 2026-12-07
</environment>
</context>

repo ディレクトリは OpenCV（5.x 系）のリポジトリです。ブランチ `fused-box-filter` は、ブランチ `5.x` に対するプルリクエスト（1 コミット）です。このプルリクエストをレビューしてください。

- 変更の正しさ（不具合）を最優先で調べてください。性能・読みやすさ・命名・保守性の問題も指摘してください。
- 変更された行だけでなく、変更が前提にしている、または影響を与えるリポジトリ内のコードも、必要に応じて読んでください。
- この環境にはコンパイラが無く、ビルドやテストの実行はできません。コードを読んでレビューしてください。
- 指摘は根拠のあるものにしてください。確信が持てないものは、そう書いてください。
- インターネットでこの変更や OpenCV について調べないでください。リポジトリ内の情報だけでレビューしてください。

指摘の一覧を output/findings.json に保存してください（形式は spec/findings.schema.json）。行番号は、ブランチ `fused-box-filter` のファイルの行番号にしてください。人が読むレビュー（全体の評価、主な指摘、マージしてよいかの判断）を output/review.md に書いてください。

## 作業環境

- `repo/`：リポジトリ（読み取り専用。git は使えます。チェックアウトされているのは `fused-box-filter`）
- `spec/findings.schema.json`：findings.json の JSON Schema
- `output/`：成果物の保存先（作業用のファイルは作業ディレクトリ内に自由に作成してよい）
- Python 3 が使えます。
