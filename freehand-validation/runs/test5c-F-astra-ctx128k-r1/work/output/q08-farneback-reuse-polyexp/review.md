# q08-farneback-reuse-polyexp

マージ保留。フレームをコピーしてバッファの使い回しを検出する設計と、fresh インスタンスとの比較は良い。ただし設定変更時に古い展開を返す条件が残る。

- **polySigma がキャッシュキーから抜けている**（`modules/video/src/optflowgf.cpp:1196`）: A→B を計算後、setPolySigma だけ変更して B→C を計算すると、B は旧 sigma の展開で C は新 sigma の展開になる。newCache.polySigma を保存しているので hit で比較し、パラメータ変更テストの tweaks にも追加すること。

- **ノルムは画像内容の一致判定ではない**（`modules/video/src/optflowgf.cpp:593`）: 8U では妥当だが CPU の calc は深度を8Uに制限しない。浮動小数の NaN を含む差に対する最大ノルムは全要素一致の証明にならない。ストライドを考慮した行単位の memcmp なら全深度で等価性を保証し、最初の不一致で終了できる。

確認方法: 直前のブランチとの差分と関連ソースの静的レビュー。ビルド・テストは未実施。
