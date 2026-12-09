# Test 5b：5 本の PR を続けてレビューする（OpenCV 5.x、imgproc + core）

設計と検証結果は [DESIGN.md](DESIGN.md)。Test 5（PR 1 本）の続きで、1 回のセッションで 5 本の PR を順にレビューさせる。

## 構成

| パス | 中身 | エージェントに見せるか |
|---|---|---|
| `prompt.md` | 依頼文 | 見せる |
| `spec/findings.schema.json` | 指摘の形式（Test 5 と同じ） | 見せる（読み取り専用） |
| `seed/make_repo.sh` | レビュー用リポジトリ `.tools/t5/review-repo-5b` を作る | 見せない |
| `seed/inject.py` | 仕込み 22 件と、PR のテストの間引き | 見せない |
| `seed/pr_messages/` | 各 PR のコミットメッセージ | （コミットとして見える） |
| `seed/expected_heads.txt` | 各ブランチのコミットハッシュ（ランナーが確かめる） | 見せない |
| `seed/make_key.py` | 正解表を作る | 見せない |
| `seed/build.sh`、`seed/verify.sh`、`hidden/` | 仕込みの検証（ローカルビルドと隠しテスト） | 見せない |
| `ground_truth/answer_key.json` | 正解表（行番号はブランチ上） | 見せない |
| `evaluation/evaluate.py`、`behavior.py` | 採点と振る舞いの分析 | 見せない |

## 実行

```bash
# リポジトリを作る（最初の 1 回。opencv の clone は tasks/test5/seed/make_repo.sh が作る）
tasks/test5b/seed/make_repo.sh
# 実行（1 本で週の枠の 20〜30% を使う見込み）
scripts/run_test5b.sh test5b-F-astra-r1 freehand
scripts/run_test5b.sh test5b-D-codex-astra-r1 codex
```

実行後、ランナーが `evaluate.py`（1 段目）と `behavior.py` を回す。

## 採点

1. `runs/<run>/judging.md` を読み、仕込みごとに、仕組みを説明している指摘があるかを判定する。
2. `judgement.template.json` を `judgement.json` にコピーして埋める。
   - 指摘の ID は「PR の番号:元の ID」（例 `3:F2`）。
   - どの仕込みにも当たらない指摘は、`extras` で valid / minor / wrong に分ける。
3. `evaluate.py` をもう一度回すと、`evaluation.{json,md}` ができる（PR ごと・難度ごとの検出数）。

```bash
.tools/gen-venv/bin/python -I tasks/test5b/evaluation/evaluate.py runs/<run>
```

## 検証をやり直すとき（任意）

```bash
tasks/test5b/seed/make_repo.sh --verify-tree      # .tools/t5/t5b-try（無ければ作る）に 5 本の PR を当てる
tasks/test5b/seed/build.sh                        # .tools/t5/build-t5b を設定してビルド（初回は時間がかかる）
tasks/test5b/hidden/build.sh build-t5b            # 隠しテストのビルド
tasks/test5b/seed/verify.sh CLEAN T C1 T+H2 ...   # 結果は .tools/t5/results5b/
```
