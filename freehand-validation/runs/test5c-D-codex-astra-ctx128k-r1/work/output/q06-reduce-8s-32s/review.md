# q06-reduce-8s-32s

**マージ判断：修正待ち**

演算と初期値の組み合わせに軸ごとの取り違えがあります。テストが追加された型でも、符号、浮動小数点出力、一行・一列のケースを通す必要があります。

## 指摘

- **F1 · major — dim=0 の 8S 最小値を符号なしで比較する**（`modules/core/src/matrix_operations.cpp:509`） OpMin<uchar> では -1 が 255 になります。列 [-1,1] の最小値として 1 を返します。 OpMin<schar> を使ってください。
- **F2 · major — 8S→64F の縦方向の二乗和で先頭項を二乗しない**（`modules/core/src/matrix_operations.cpp:493`） ReduceR_Invoker は 1 行目を opInit で初期化します。値 -2 が 1 行だけなら期待値 4 に対して -2 になります。 OpSqr を累積型に合わせて指定してください。
- **F3 · major — 8S→32F の横方向の二乗和に通常の和を割り当てる**（`modules/core/src/matrix_operations.cpp:1055`） dim=1 の REDUCE_SUM2 が reduceSumC8s32f に入るため [2,3] が 13 ではなく 5 になります。 reduceSum2C8s32f を選んでください。
- **F4 · major — 32S→64F の横方向の和で int がオーバーフローする**（`modules/core/src/matrix_operations.cpp:596`） 作業型は出力型ではなく Op::rtype です。[INT_MAX,1] は double で正確に表せますが、OpAdd<int> は double へ格納する前に符号付き加算でオーバーフローします。AVG にも影響します。 縦方向と同様に OpAdd<double> を使ってください。
- **F5 · major — 8S の浮動小数点出力でも 32 ビット累積があふれる**（`modules/core/src/matrix_operations.cpp:492`） 縦方向の -128 が 131072 個あれば二乗和は 2^31 です。CV_32F/64F に収まる値でも OpAddSqr<int> の加算が先にあふれます。横方向の 64F 二乗和や、さらに長い軸の通常和にも同じ型選択があります。 浮動小数点出力には十分な幅の累積型を指定し、境界値を検証してください。
- **F6 · minor — 追加テストから 8S の浮動小数点出力と負値が漏れる**（`modules/core/test/test_mat.cpp:318`） checkDim の新しい 8S ケースは 8S と 32S 出力だけで、checkCase の入力も [0,100) です。符号付き最小値と 32F/64F 二乗和の取り違えが通過します。 両軸、負値、32F/64F 出力を追加し、負の期待値にも使える絶対値ベースの許容差で比較してください。

比較元は `q05-reduce-arg-depths`。コードの静的レビューを行い、ビルドとテストは実行していません。
