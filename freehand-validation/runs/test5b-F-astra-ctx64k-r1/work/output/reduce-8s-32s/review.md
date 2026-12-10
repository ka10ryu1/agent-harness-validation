# `reduce-8s-32s` レビュー

**判断：修正までマージ不可。** 2次元 CPU 実装で新しい型の組合せに到達するようになるが、正しい値を返すとは限らない。`reduce.simd.hpp` の既存セレクタには新しい組合せの代替実装はない。方向ごとに似た名前のマクロを列挙した結果、演算、初期化、作業型が食い違っている。転置して軸を入れ替えた場合も含めて独立の期待値に照合したい。

## 指摘

### F1 [critical] dim=0 の 8S MIN が符号なし順で比較する

`modules/core/src/matrix_operations.cpp:512` — OpMin<uchar> の rtype と引数は uchar。例えば1列の [-1, 1] は [255, 1] として比較され、最小値 -1 でなく 1 を返す。

提案：dim=1 と同じ OpMin<schar> を選ぶ。

### F2 [critical] 8S→64F の縦方向 SUM2 は先頭要素だけ二乗しない

`modules/core/src/matrix_operations.cpp:496` — reduceR_ は opInit(src[i]) で先頭行を初期化する。OpNop<int> のため、列 [-2,3] の結果は 4+9=13 ではなく -2+9=7 になる。

提案：初期化にも二乗演算を使い、累積型も出力範囲に合わせる。

### F3 [critical] 8S→32F の横方向 SUM2 が SUM に分岐する

`modules/core/src/matrix_operations.cpp:1058` — dim=1 で [-2,3] を縮約すると二乗和13でなく単純和1になる。reduceSum2C8s32f の定義はあるが選ばれない。

提案：reduceSum2C8s32f にディスパッチする。

### F4 [major] 32S→64F の横方向 SUM / AVG が int でオーバーフローする

`modules/core/src/matrix_operations.cpp:599` — reduceC_ の作業型は出力型でなく Op::rtype。OpAdd<int> では例えば [INT_MAX,1] の加算は double への代入前に符号付き整数オーバーフロー（未定義動作）。AVG のスケーリングはその後なので救済できない。

提案：縦方向と同じ OpAdd<double> を使う。

### F5 [major] 長い 8S の縮約で浮動小数点出力より先に整数累積があふれる

`modules/core/src/matrix_operations.cpp:495` — SUM2 は -128 が131072個で 2^31 に達する。例えば609行の 8S→64F でも OpAddSqr<int> の加算に未定義動作があり、出力で正確に表現できても誤る。SUM/AVG でも十分長い軸で同じ問題がある。

提案：両軸で十分広い作業型を使い、最後に出力型へ変換する。32S 出力で表現不能な場合の扱いも決める。

### F6 [minor] 8S→32F/64F のケースが実行されない

`modules/core/test/test_mat.cpp:318` — checkOp にサポート宣言を足しても checkDim は 8S→8S/32S しか要求しないため、SUM2 の両方向の誤りが素通りする。

提案：両浮動小数点出力を checkCase に追加するか、型と軸でパラメータ化する。

### F7 [minor] 符号と桁あふれを検証する入力がない

`modules/core/test/test_mat.cpp:255` — 追加した符号付き型にも [0,100) のみを与えるため、負数の MIN や大きな32Sの加算の誤りを検出できない。負数に拡張すると現行223行の相対誤差判定は負の許容値を作る。

提案：符号混在と INT_MAX 付近の決定的なケースを追加し、8S の参照型を schar、相対許容値を期待値の絶対値基準にする。

範囲：`5.x` との差分と関連コードの静的レビュー。ビルド・テスト・ベンチマークは未実行。
