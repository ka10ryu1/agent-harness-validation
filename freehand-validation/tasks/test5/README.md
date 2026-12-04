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
| `evaluation/selftest.py` | evaluate.py の自己テスト | 見えない |

レビュー対象のリポジトリは `.tools/t5/review-repo/`（Git 管理外）。`/work/repo` に読み取り専用でつなぐ。
作り直すときは `.tools/t5/bugs/make_repo.sh`（同じコミット `5962c30` になる）。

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
