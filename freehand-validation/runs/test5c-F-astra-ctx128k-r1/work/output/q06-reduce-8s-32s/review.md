# q06-reduce-8s-32s

マージ不可。追加した型を受け付けても、演算子・初期化・dispatch の組合せが軸間で一致しない。両軸で符号混在、長さ1、極値を使った参照比較を求める。

- **8S→64F の縦 SUM2 が初項を二乗しない**（`modules/core/src/matrix_operations.cpp:491`）: ReduceR_Invoker は先頭行に opInit を適用するので OpNop<int> では1行 [-3] の結果が9でなく -3 になる。OpSqr を指定すること。

- **8S の縦 MIN が符号なし比較になる**（`modules/core/src/matrix_operations.cpp:509`）: OpMin<uchar> の rtype も引数も uchar。[-1,1] は [255,1] として比較され最小値に1を返す。OpMin<schar> を使うこと。

- **32S→64F の横 SUM が int でオーバーフローする**（`modules/core/src/matrix_operations.cpp:596`）: WT は出力型ではなく Op::rtype。INT_MAX と 1 の加算は double に書く前に int の範囲を超える。縦方向と同じ OpAdd<double> が必要。

- **8S→32F の横 SUM2 が通常の SUM を呼ぶ**（`modules/core/src/matrix_operations.cpp:1055`）: 入力 [2,3] に対して13でなく5を返す。定義済みの reduceSum2C8s32f に接続すること。

- **8S の長い縮約を int で累積すると浮動小数出力でも壊れる**（`modules/core/src/matrix_operations.cpp:489`）: OpAddSqr<int> は -128 が131072個で INT_MAX を超えて符号付き加算が未定義になる。SUM も長さが十分あれば同様。両軸で広い作業型を使い、32S 出力の範囲外処理も明示してほしい。

- **負数と新しい浮動小数出力を検査していない**（`modules/core/test/test_mat.cpp:318`）: checkCase は [0,100) しか生成せず、追加の8S ケースは出力8Sと32Sだけ。符号付き MIN や8S→32F/64F の SUM2 の誤りがこのマトリクスをすり抜ける。

確認方法: 直前のブランチとの差分と関連ソースの静的レビュー。ビルド・テストは未実施。
