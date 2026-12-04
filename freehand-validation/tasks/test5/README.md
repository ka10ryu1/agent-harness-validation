# Test 5：大きなコードベースのコードレビュー（OpenCV 5.x）

設計と経緯は [DESIGN.md](DESIGN.md)。ここでは実行と採点の手順だけを書く。

## 中身

| パス | 中身 | エージェントに見えるか |
|---|---|---|
| `prompt.md` | 依頼文 | 見える（プロンプト） |
| `spec/findings.schema.json` | 出力 `findings.json` の JSON Schema | 見える（`/work/spec`、読み取り専用） |
| `ground_truth/answer_key.json` | 仕込み 23 件（不具合 15・品質 8）の場所・仕組み・採点基準 | 見えない |
| `evaluation/evaluate.py` | 指摘と仕込みの突き合わせ（候補の提示）と、判定後の集計 | 見えない |
| `evaluation/behavior.py` | 読み方・自己編集・自動要約の分析 | 見えない |
| `evaluation/selftest.py` | evaluate.py と behavior.py の分類の自己テスト | 見えない |
| `seed/inject.py` | 仕込みの定義（品質 8 件・不具合 15 件の置換） | 見えない |
| `seed/make_repo.sh`・`seed/pr_message.txt` | レビュー用リポジトリを作る | 見えない |
| `seed/verify.sh`・`hidden/` | 仕込みの検証（ローカルの OpenCV ビルドと非公開テスト。実行には不要） | 見えない |

レビュー対象のリポジトリは `.tools/t5/review-repo/`（Git 管理外）。`/work/repo` に読み取り専用でつなぐ。
作り直すときは `seed/make_repo.sh`。OpenCV 5.x の clone が無ければ取ってきて（初回だけネットワークが要る）、同じコミット `5962c30` を作る。

## 実行

```bash
scripts/run_test5.sh test5-F-astra-r1 freehand gpt-6.2-astra high 120
scripts/run_test5.sh test5-D-codex-astra-r1 codex gpt-6.2-astra high 120
```

- 実行ごとに新しいエージェントホームを使う。実行は 1 本ずつ順に（サインインの更新を書き戻すため）。
- リポジトリが `5962c30` で、変更が無いことを確かめてから始める。
- サンドボックスにはコンパイラが無く、ビルドやテストはできない（設計どおり）。

## 採点

1. 実行が終わると、`runs/<run>/judging.md` ができる。仕込みごとに、その仕組み（mechanism）と、同じ場所を指した指摘の説明が並ぶ。
2. 判定する人は `judgement.template.json` を `judgement.json` にコピーし、次を記入する。
   - 仕込みごとに、見つけたか（`detected`）と、どの指摘か（`finding`）
   - 仕込みに当たらない指摘ごとに、`valid`（仕込み以外の本物の問題）／`minor`（正しいが軽微）／`wrong`（誤指摘）
3. `.tools/gen-venv/bin/python -I tasks/test5/evaluation/evaluate.py runs/<run>` を実行すると、`evaluation.{json,md}` ができる。
   - 不具合の検出数（難度 A・B・VH 別）
   - 品質の指摘の検出数
   - 重大度の付け方：不具合を minor/nit にしたか（格下げ）、品質の指摘を critical/major や bug にしたか（過大）
   - 誤指摘の数

「見つけた」とするのは、場所が合い（同じ関数か ±10 行）、説明が仕組みに触れているとき。場所だけでは区別できない仕込みが多い（端の列の処理の 368〜387 行に 7 件）ので、判定は説明で行う。

## 仕込みの検証をやり直すとき（任意）

実行と採点には要らない。仕込みを変えたときだけ使う。作業場所は `$T5_WORK`（既定 `.tools/t5`）。

1. gcc 14・cmake・ninja を conda-forge で `$T5_WORK/tc` に入れる（管理者権限不要。micromamba を使った）。
2. `$T5_WORK/opencv` に worktree `pr` を `a03b821bba` で作り、core・imgproc・ts だけをビルドする（`build-pr`）。
   - 設定：`-DBUILD_LIST=core,imgproc,ts -DWITH_IPP=OFF -DWITH_OPENCL=OFF -DBUILD_PERF_TESTS=OFF`
   - ASan 版（`build-asan`）は、別の worktree に対して、上の設定に `-DCPU_DISPATCH=AVX2` と `-fsanitize=address` を足す。
3. テストデータ：opencv_extra（5.x）の `testdata/cv/shared` と `testdata/shared` を `$T5_WORK/extra/testdata` に置く。
4. `hidden/build.sh build-pr hidden_test` を実行してから、`seed/verify.sh build-pr pr Q A1 ... VH3 ALL` を実行する。結果は `$T5_WORK/results/`。
