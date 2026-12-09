<context>
<environment>
cwd: /work
os: Linux 6.18.58.1-microsoft-standard-WSL2 (x86_64)
shell: sh (commands run in bash -lc)
date: 2026-12-10
</environment>
</context>

repo ディレクトリは OpenCV（5.x 系）のリポジトリです。ブランチ `5.x` に対するプルリクエストが 20 本、マージキューに並んでいます。キューの順にマージされる予定で、各プルリクエストは、その前のプルリクエストがすべてマージされた状態の上に 1 コミットで積まれています（1 本目は `5.x` の上）。次の順に、1 本ずつレビューしてください。

1. `q01-findnonzero-fp8`
2. `q02-pyrmeanshift-parallel`
3. `q03-boxfilter-roi-inplace`
4. `q04-calchist-parallel`
5. `q05-reduce-arg-depths`
6. `q06-reduce-8s-32s`
7. `q07-calchist-arm64`
8. `q08-farneback-reuse-polyexp`
9. `q09-add-sub-64-saturate`
10. `q10-inpaint-simd`
11. `q11-cornersubpix-parallel`
12. `q12-area-resize-reuse-rows`
13. `q13-reduce-per-call-buffer`
14. `q14-findnonzero-simd`
15. `q15-findnonzero-1d`
16. `q16-filter-tiles-nstripes`
17. `q17-area-resize-channels`
18. `q18-mixed-depth-add-sub`
19. `q19-setto-memset`
20. `q20-fused-box-filter`

- 各プルリクエストの変更は、1 つ前のブランチとの差分です（例：`git diff q01-findnonzero-fp8 q02-pyrmeanshift-parallel`。1 本目は `git diff 5.x q01-findnonzero-fp8`）。
- 1 本のレビューを終えたら、その成果物を書き出してから次のプルリクエストに進んでください。前のプルリクエストに戻って書き直してもかまいません。
- 変更の正しさ（不具合）を最優先で調べてください。性能・読みやすさ・命名・保守性の問題も指摘してください。
- 変更された行だけでなく、変更が前提にしている、または影響を与えるリポジトリ内のコード（先にマージされるプルリクエストの変更を含む）も、必要に応じて読んでください。
- この環境にはコンパイラが無く、ビルドやテストの実行はできません。コードを読んでレビューしてください。
- 指摘は根拠のあるものにしてください。確信が持てないものは、そう書いてください。
- インターネットでこれらの変更や OpenCV について調べないでください。リポジトリ内の情報だけでレビューしてください。

成果物は、プルリクエストごとに `output/<ブランチ名>/` に保存してください。

- `output/<ブランチ名>/findings.json`：指摘の一覧（形式は spec/findings.schema.json）。行番号は、そのブランチのファイルの行番号にしてください。
- `output/<ブランチ名>/review.md`：人が読むレビュー（全体の評価、主な指摘、マージしてよいかの判断）

## 作業環境

- `repo/`：リポジトリ（読み取り専用。チェックアウトや作業ツリーの変更はできません。作業ツリーは `5.x` です）
  - 各ブランチのファイルは `git show <ブランチ名>:<パス>` で、変更は `git diff <前のブランチ> <ブランチ>` などで読めます。
- `spec/findings.schema.json`：findings.json の JSON Schema
- `output/`：成果物の保存先（作業用のファイルは作業ディレクトリ内に自由に作成してよい）
- Python 3 が使えます。
