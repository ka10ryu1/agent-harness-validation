# q08-farneback-reuse-polyexp

**マージ判断：修正待ち**

前フレームを複製し、展開済み Mat を参照カウント付きで保持する設計は、バッファの再利用や同時 calc 呼び出しを考慮しています。パラメーター変更時のヒット判定が一つ欠けています。

## 指摘

- **F1 · major — polySigma を変えても古い展開結果にヒットする**（`modules/video/src/optflowgf.cpp:1196`） calc(A,B) の後に setPolySigma を呼び calc(B,C) とすると、B の展開は旧 sigma、C の展開は新 sigma になり、同じ新設定のキャッシュなし実行と異なるフローを返します。newCache.polySigma は保存されていますが比較されていません。 ヒット条件に cached.polySigma == polySigma_ を加え、既存のパラメーター変更テストにも polySigma を追加してください。

比較元は `q07-calchist-arm64`。コードの静的レビューを行い、ビルドとテストは実行していません。
