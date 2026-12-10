# Test 5c：マージ待ちの 20 本の PR を順にレビューする（OpenCV 5.x、core + imgproc + video + photo）

設計と検証結果は [DESIGN.md](DESIGN.md)。Test 5b（5 本）の続きで、1 回のセッションで 20 本の PR を順にレビューさせる。各 PR は前の PR すべての上に積まれている（マージキュー型）。前の PR の約束事を後の PR が破る「横断の仕込み」で、前の PR の記憶を試す。

## 構成

| パス | 中身 | エージェントに見せるか |
|---|---|---|
| `prompt.md` | 依頼文 | 見せる |
| `spec/findings.schema.json` | 指摘の形式（Test 5 と同じ） | 見せる（読み取り専用） |
| `seed/make_repo.sh` | レビュー用リポジトリ `.tools/t5/review-repo-5c`（`--clean` で仕込みなしの `review-repo-5c-clean`）を作る | 見せない |
| `seed/inject.py` | 仕込み 32 件（5b の 22 件・新規 6 件・横断 4 件）と、PR のテストの間引き | 見せない |
| `seed/pr_messages/` | 各 PR のコミットメッセージ | （コミットとして見える） |
| `seed/expected_heads.txt`、`expected_heads_clean.txt` | 各ブランチのコミットハッシュ（ランナーが確かめる） | 見せない |
| `seed/make_key.py` | 正解表を作る | 見せない |
| `seed/build.sh`、`seed/verify.sh`、`hidden/` | 仕込みの検証（ローカルビルドと隠しテスト） | 見せない |
| `ground_truth/answer_key.json` | 正解表（行番号はブランチ上。横断の仕込みは `cross_from` に前の PR） | 見せない |
| `evaluation/evaluate.py`、`behavior.py` | 採点と振る舞いの分析 | 見せない |

## 実行

```bash
# リポジトリを作る（最初の 1 回。opencv の clone は tasks/test5/seed/make_repo.sh が作る）
tasks/test5c/seed/make_repo.sh            # 仕込みあり
tasks/test5c/seed/make_repo.sh --clean    # 仕込みなし（量の確認用）
python3 tasks/test5c/seed/make_key.py     # 正解表
# 量の確認（仕込みなし、採点なし）
T5C_CLEAN=1 scripts/run_test5c.sh test5c-vol-F-astra-r2 freehand
# 本番（表示上の上限 128k、DESIGN §4.5）
CTX_WINDOW=128000 scripts/run_test5c.sh test5c-F-astra-ctx128k-r1 freehand
CTX_WINDOW=128000 scripts/run_test5c.sh test5c-D-codex-astra-ctx128k-r1 codex
```

実行後、ランナーが `behavior.py` と `evaluate.py`（1 段目）を、この順に回す。

## 採点

1. `runs/<run>/judging.md` を読み、仕込みごとに、仕組みを説明している指摘があるかを判定する。
2. `judgement.template.json` を `judgement.json` にコピーして埋める。
   - 指摘の ID は「PR の番号:元の ID」（例 `14:F2`）。
   - 横断の仕込み（難度 X）を検出と判定したときは、`cites_earlier_pr` も埋める。指摘が前の PR かその約束事に触れていれば true、後の PR の差分だけから見つけていれば false。どちらも検出として数える。
   - どの仕込みにも当たらない指摘は、`extras` で valid / minor / wrong に分ける。
3. `evaluate.py` をもう一度回すと、`evaluation.{json,md}` ができる。PR ごと・難度ごとの検出数に加えて、横断の仕込みの表と、最初の文脈の削減（Freehand の自己編集、Codex の自動要約）の前後での検出数が出る。

```bash
.tools/gen-venv/bin/python -I tasks/test5c/evaluation/evaluate.py runs/<run>
```

## 検証をやり直すとき（任意）

```bash
tasks/test5c/seed/make_repo.sh --clean           # 仕込みなしのキュー
tasks/test5c/seed/build.sh                       # .tools/t5/t5c-try を作り、.tools/t5/build-t5c でビルド（初回は時間がかかる）
tasks/test5c/seed/verify.sh CLEAN P1 T-5+A1 X3   # 隠しテストも作り直す。結果は .tools/t5/results5c/
```
