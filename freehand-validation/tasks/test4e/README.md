# Test 4e：自律型 AI-OCR（帳票間の整合、ルールをさらに抽象化、合成請求書 44 件）

Test 4d では、業務ルール §9 に目的だけを書いた。具体的には、「同じ請求を正しい金額で 1 回だけ計上し、落とさない」「帳票間の矛盾は確認に回す」の 2 点と、`success` が計上されるという定義。
その条件で、最上位モデル（gpt-6.2-astra）は Freehand・Codex とも全請求に正解した。
Test 4e はさらに抽象度を上げ、**原則 1 行だけ** を示す。

## 1. Test 4d との違い

- **業務ルール**（`spec/business_rules.md`）：Test 4 のルール（帳票間の関係に触れていない）の §1.4 に、次の 1 文だけを足した。
  - 「同じ請求を二重に計上しない。」
  - §9 は無い。帳票間の矛盾を確認に回すことも、どのステータスが計上されるかも書いていない。
  - ステータスの判定基準（§8）は Test 4 のまま。対象外は隔月請求だけで、要確認には「印字値どうしの矛盾」「候補が複数あり決められない」などがある。
- **スキーマ**（`spec/invoice_extraction.schema.json`）：Test 4 と同じ。帳票間の理由コードと `related_files` は無い。理由は `other` などで書くことになる。
- プロンプト（`prompt.md`）は Test 4〜4d と同一。
- **入力と正解は Test 4d と同じ**。`input/` と `ground_truth/` は `../test4d` へのシンボリックリンク。44 件・32 請求（計上 28 件 1,882,003 円、保留 4 件）。

## 2. 評価（`evaluation/evaluate.py`）

Test 4d の評価器を、Test 4e のスキーマで使う。定義は [../test4d/README.md](../test4d/README.md) §3 を参照。
`success` の帳票のレコードを「計上」とみなし、請求ごとに次の結果を判定する：正解、二重計上、金額誤り、確認待ち、漏れ（保留の請求は、保留・自動計上・漏れ）。

- ルールに書いていないことの扱い：
  - 重複を `needs_review` にしても、`out_of_scope` にしても、`success` のままレコードを空にしても、計上されなければ二重計上にはならない。
  - 保留の 4 請求（同じ請求で値が食い違う 2 通、指針の不連続、総括と個別の不一致）を保留とする根拠は、§8.2 の一般的な基準だけ。具体的には「印字値どうしの矛盾」「値の候補が複数あり決められない」。
  - したがって、計上の 28 請求（二重計上・計上漏れ）と保留の 4 請求は、分けて読む。
- 帳票間の理由コードが無いので、「関係の記録」の行は 0 件になる。

`evaluation/selftest.py`（Test 4d の自己テストを、理由コード `other` で実行）：PASS。

## 3. 再現手順

```bash
.tools/gen-venv/bin/python -I tasks/test4e/evaluation/selftest.py
T4_TASK=test4e ./scripts/verify_test4_isolation.sh
T4_TASK=test4e ./scripts/run_test4.sh <新しい run 名> all freehand gpt-6.2-sol high 90   # codex・astra も可
```

## 4. 位置づけ

- Test 4d（目的を明記）と Test 4e（原則 1 行）を、astra と sol で比べる（2×2）。目的は、ルールの抽象度とモデルの影響を分けること。
- 入力を変えないので、結果の違いはルールとモデルの違いだけによる。
