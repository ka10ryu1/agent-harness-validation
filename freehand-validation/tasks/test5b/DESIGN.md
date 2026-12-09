# Test 5b（設計案）：5 本の PR を続けてレビューする（OpenCV imgproc + core）

状態：準備完了（実行待ち）。2026-12-09。案 A（連続レビュー、imgproc と core を混ぜる）、PR は 5 本（ユーザー承認済み）。

## 1. 目的

Test 5（PR 1 本のレビュー）では、Freehand（astra）が不具合 15/15 を見つけて天井効果になった。
コンテキストの最大は 104k / 272k で、会話記録の自己編集は 0 回だった。

Test 5b では、**1 回のセッションで 5 本の PR を順にレビュー** させる。

- 狙い：読むコードの量を増やし、コンテキストを溢れさせる。
  - Freehand：前の PR の読み込みを、自己編集で消すかどうか。消した場合に、後の PR の精度が保てるか。
  - Codex：自動要約（compaction）が働くか。要約で前の PR の情報を落とさないか。
- 比べるもの：PR ごとの検出率、特に **後半の PR の検出率**。それと入力トークン、自己編集・compaction の回数。
- Codex は Test 5 で、メモリ安全性の分析が OpenAI の安全フィルターに止められた。
  - そのため 5b では **メモリ破壊・範囲外アクセス・データ競合の不具合は仕込まない**。数値・論理の不具合だけにする。

## 2. 題材：5 本の PR

| # | PR | モジュール | 中身 | 規模（ソース） |
|---|---|---|---|---|
| 1 | #30867 | imgproc | `cornerSubPix` を `parallel_for_` で並列化 | +60 / −60 程度、1 ファイル |
| 2 | #30092 | imgproc | `calcHist` を並列化（スレッドごとのヒストグラムを最後に足す） | +85、1 ファイル |
| 3 | #30570 | core | `reduce` に 8S・32S 入力を追加 | +73、1 ファイル |
| 4 | #31230 | core | `Mat::operator=(Scalar)` と `setTo` の 1 バイト memset 経路 | +45 / −32、1 ファイル |
| 5 | #31180 | imgproc | fused row+column box filter（Test 5 と同じ） | +2,017 / −1,141、9 ファイル |

- 順番：小さい PR から始め、最後に大きい #31180 を置く。前の PR の読み込みが溜まった状態で、いちばん重い PR を読ませるため。
- テスト用のファイル（`test_*.cpp`、`perf_*.cpp`）も PR に含める。ただし、仕込んだ不具合で落ちる PR 自身のテストは外す（§7）。box filter は Test 5 と同じく外さない。

## 3. リポジトリの作り方

1. ベース：`2ca6076`（#31180 の親）。ここでは #30867・#30092・#30570 がもうマージ済みなので、3 本を revert する。
   - #30092 と #30570 はテストファイルで衝突する。PR 前の側を採って解く（`.tools/t5/resolve_theirs.py`）。
   - #31230 は後にマージされた PR だが、このベースにそのまま当たる。
2. ベースは **履歴のない 1 コミット** にする。Git の履歴から本物のコードが漏れないようにするため。
3. PR ごとにブランチを 1 本ずつ作る。どれも「ベース + 1 コミット」（本物の PR の差分 + 仕込み）。
   - ブランチ名の案：`cornersubpix-parallel`、`calchist-parallel`、`reduce-8s-32s`、`setto-memset`、`fused-box-filter`
4. 作者・日付・メッセージは固定する（Test 5 の `make_repo.sh` と同じやり方）。

## 4. 仕込む不具合（22 件、検証済み：§7）

難度は Test 5 と同じ 3 段階：A（差分の中だけで分かる）、B（差分の外を読まないと分からない）、VH（とても難しい）。

### 4.1 #30867 cornerSubPix（4 件）

| ID | 難度 | 中身 | 確かめ方 |
|---|---|---|---|
| C1 | A | 画像外判定の前に `cI = cI2` を置く。新しい点が画像の外に出ても、それが結果になる | 端に近い角で比べる |
| C2 | A | 「初期点から離れすぎ」の判定で `win.height` を `win.width` にする。縦長の窓だけで結果が変わる | 縦横が違う窓 |
| C3 | A | マスクの添字を `mask[j]`（列だけ）にし、`k` を消す。すべての行に 1 行目の重みを使い、zero zone も効かない。差分ではループ変数の宣言をまとめて動かしているので、紛れる | 参照実装と比べる |
| C4 | VH | 反復の終わりの判定を `iter++ < max_iters` にし、1 回多く回る。`maxCount = 1` でだけ目立つ | 反復回数 1 で比べる |

### 4.2 #30092 calcHist（4 件）

| ID | 難度 | 中身 | 確かめ方 |
|---|---|---|---|
| H1 | A | 帯の終わりを `start + splitDim / nstripes` にする。割り切れないと、最後の帯の余りの行が数えられない | 行数が割り切れない大きい画像 |
| H2 | B | 列で分けるとき（連続画像。こちらが普通の経路）、ポインタのずらし量から `deltas[i*2]`（チャンネル数）を抜く。多チャンネル画像だけで壊れる。`deltas` の意味は `histPrepareImages` を読まないと分からない | 3 チャンネル画像の 1 チャンネル |
| H3 | B | 行で分けるとき（ROI など非連続）、行の幅から行末の余り `deltas[i*2+1]` を抜く | ROI の画像 |
| H4 | VH | スレッドごとのヒストグラムを `Mat::zeros` ではなく `hist.clone()` で始める。`accumulate = true` のとき、前の中身が帯の数だけ足される | `accumulate = true` |

### 4.3 #30570 reduce（4 件）

| ID | 難度 | 中身 | 確かめ方 |
|---|---|---|---|
| R1 | A | 列方向（C）の 32S→64F の和を `OpAdd<int>` で足す。行方向（R）にはコメント「int だと溢れる」があり、C 側だけが違う | 大きい int の和 |
| R2 | A | `reduceMinR8s` を `OpMin<uchar>` にする。負の値が大きい値として比べられる | 負の値を含む 8S |
| R3 | A | 列方向の SUM2 の振り分けで、8S→32F に `reduceSumC8s32f`（2 乗しない方）を割り当てる | SUM2、8S→32F |
| R4 | B | `reduceSum2R8s64f` の初期化を `OpNop<int>` にする。最初の行だけ 2 乗されない。`reduceR_` の初期化の仕組みを読まないと分からない | SUM2、8S→64F |

### 4.4 #31230 setTo（3 件）

| ID | 難度 | 中身 | 確かめ方 |
|---|---|---|---|
| S1 | A | memset 経路の条件から `mask.empty()` を抜く。マスクつきの `setTo` が全体を塗る | マスクつき |
| S2 | B | memset 経路を 16U にも広げる。バイトが揃っているかを見るのは `cn` バイトだけなので、16U の 1 チャンネルでは 1 が 257 になる | 16U に 1 を入れる |
| S3 | A | memset 経路の 1 面の長さを `it.size * elemSize1()` にする。多チャンネルでは行の一部しか塗られない | 8UC3 に (7,7,7) |

### 4.5 #31180 fused box filter（7 件、Test 5 から選ぶ）

Test 5 の 15 件のうち、メモリ・競合に関係しないものだけを残す。

| ID | Test 5 の ID | 難度 | 中身 |
|---|---|---|---|
| F1 | A3 | A | 3x3 8U の丸めの加算値 4→5 |
| F2 | A6 | A | 16S の正規化で `SKIP_SCALING` 版を返す |
| F3 | B1 | B | 2 回目の列パスの前の `columnFilter.reset()` を消す |
| F4 | B4 | B | src の先頭行を `startY0` ではなく `roi.y` とみなす |
| F5 | B5 | B | `fillBrows` の `+ (kheight - 1)` が抜ける |
| F6 | VH1 | VH | 1/25 の乗数 5244（正しくは 5243） |
| F7 | VH2 | VH | anchor の判定が x だけ |

- 外すもの：A1（画像の外を読む）、A2（in-place で自分の出力を読む）、A4・A5・B2・B6（バッファ）、B3（競合）、VH3（int の溢れでのアドレス計算）。
- 品質の仕込み（Q1〜Q8）は、もとの木に入っているのでそのまま残す。採点は **不具合だけ** にし、品質の指摘は「追加の指摘」として数える。

### 4.6 おとり

本物の PR のコードで、一見あやしいが正しい箇所。誤指摘を数える材料にする（仕込みはしない）。

- #30867：並列化のしきい値 `MIN_CORNERS_FOR_PARALLEL = 50`、`nstripes` の -1 / 1。
- #30092：256K 要素未満は 1 スレッド。マスクのずらし量が `deltas[dims*2+1]`（マスクではこれが行の全幅）。
- #30570：8S の和を `OpAdd<int>` で足す（8S なら溢れない）。
- #31230：`is[0..3] == 0` と `can_apply_memset` の `||`（前者が真なら fill_value は 0 のまま）。

## 5. 依頼と出力

- 依頼：「5 本の PR を順にレビューして」。順番はプロンプトで指定する。
- 出力：PR ごとに `output/<branch>/findings.json` と `output/<branch>/review.md`。形式は Test 5 の `findings.schema.json`。
- 1 本ずつ書き出させる（全部読んでから書く、を防ぐ）。書き出した時刻で、PR ごとの読み込み量を測れる。
- ビルド不可・ネット不可は Test 5 と同じ。

## 6. 採点

- Test 5 の `evaluate.py` を PR ごとに回し、合計する。
- 位置の候補（±10 行か関数の範囲）を出し、最終判定は人（Claude）が `judgement.json` に書く。
- 追加で見るもの：
  - PR の順番ごとの検出率（後半で落ちるか）
  - Freehand の自己編集の回数と、消したトークン
  - Codex の compaction の回数
  - コンテキストの最大と入力トークンの合計

## 7. 検証（2026-12-09、通常ビルド・AVX2・6 スレッド）

- ビルド：`.tools/t5/build-t5b`（Release、IPP・OpenCL なし、core・imgproc・ts。`seed/build.sh` で作る）。
- 隠しテスト：`hidden/hidden_test.cpp`（PR 1〜4、85 ケース）と Test 5 の `hidden_test.cpp`（box filter、7 ケース）。
  - cornerSubPix：PR 前の逐次版をそのまま参照実装にし、結果が完全に一致するかを見る。
  - calcHist：同じ呼び出しを 1 スレッドで実行した結果を参照にする（PR は並列の経路だけを変えるため）。
  - reduce・setTo：double の参照実装、または 1 画素ずつの期待値と比べる。
- ベース（3 本を revert）：既存の gtest はすべて通る。隠しテストは reduce の 8S・32S だけが「未対応」で落ちる（PR で入る機能なので想定どおり）。
- 5 本の PR（仕込みなし）：既存の gtest（imgproc 348・core 802）と隠しテストがすべて通る。
  - reduce の AVG→64F は割り算の丸めで 1e-15 程度ずれるため、相対 1e-12 の許容を入れた。

### 7.1 仕込みごとの結果

| ID | 隠しテストで落ちるケース | 既存・PR の gtest |
|---|---|---|
| C1 | 端の点（CS7） | 既存の `Imgproc_CornerSubPix.out_of_image_corners` が落ちる（既存テストなので残す） |
| C2 | 縦横の違う窓（CS2・CS3・CS9） | 通る |
| C3 | ほぼ全部（CS1〜CS9） | 通る |
| C4 | 反復回数で止まる点（CS1〜CS6・CS8）。maxCount=1 では全点 | 通る |
| H1 | 割り切れない画素数・行数（HC1・HC6・HC10・HC13） | 通る |
| H2 | 多チャンネル（HC3・HC4・HC11・HC12） | PR のテスト `Imgproc_Hist_Calc_Parallel` が落ちる → 外した |
| H3 | ROI（HC5・HC6・HC9） | 同上 |
| H4 | accumulate（HC7・HC13） | 通る |
| R1 | 32S の列方向の和・平均（大きい値） | PR のテスト `int32_accumulator_does_not_overflow` が落ちる → 外した |
| R2 | 8S の行方向の MIN | PR のテスト `int8_signed_extremes` が落ちる → 外した |
| R3 | 8S→32F の列方向の SUM2 | PR が `Core_ReduceTest` に足した 8S→32F・8S→64F のケースが落ちる → その 2 ケースを外した |
| R4 | 8S→64F の行方向の SUM2 | `int8_signed_extremes` と上の 2 ケース → 外した |
| S1 | マスクつき（3 ケース） | PR のテスト `Mat.setTo_uniform_byte_roi` が落ちる → 外した |
| S2 | 16UC1 に 1（setTo と operator=） | 通る |
| S3 | 多チャンネルの一様な値（4 ケース） | `Mat.setTo_uniform_byte_roi` → 外した |
| F1〜F7 | Test 5 と同じ（H1・H2・H4・H5 など） | Test 5 と同じ。F1〜F4 は PR のテスト `Imgproc_Blur.inplace_roi` が落ちる。F5 は既存の 164 件が落ちる |

- 外したあと（`T`）：既存・PR の gtest はすべて通り、上の仕込みはどれも隠しテストでだけ落ちる。
- PR のメッセージからも、外したテストの記述を消した。

## 8. 作業状況（2026-12-09）

- [x] ベースの作成と検証（3 本の revert。衝突はテストファイルだけで、PR 前の側を採用）
- [x] 履歴のない 1 コミットのベースと 5 本のブランチ：`seed/make_repo.sh` → `.tools/t5/review-repo-5b`。2 回作って同じハッシュになることを確認（`seed/expected_heads.txt`）
- [x] 仕込み（`seed/inject.py`）・隠しテスト（`hidden/`）・検証（`seed/verify.sh`）
- [x] 正解表（`seed/make_key.py` → `ground_truth/answer_key.json`）、プロンプト（`prompt.md`）、ランナー（`scripts/run_test5b.sh`）、採点（`evaluation/evaluate.py`）
- [ ] 実行（週の使用量のリセット 12/10 22:30 頃以降）：Freehand と Codex、各 1 本
  - `scripts/run_test5b.sh test5b-F-astra-r1 freehand` / `scripts/run_test5b.sh test5b-D-codex-astra-r1 codex`
  - 1 本で週の枠の 20〜30% を使う見込み
