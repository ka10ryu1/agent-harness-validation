# q05-reduce-arg-depths

**マージ判断：修正待ち**

追加した深度はディスパッチされますが、FP8 と Bool の格納バイトを数値・論理値として比較する際の変換が欠けています。

## 指摘

- **F1 · critical — FP8 の符号付き格納バイトをそのまま比較している**（`modules/core/src/minmax.dispatch.cpp:556`） E4M3FN の -1 (0xb8) と -2 (0xc0) ではキーが -72 と -64 になり、argmin は -1 を選びます。FN の +0 と -0 の同値性も失われ、NaN を通常の極値候補として比較します。FNUZ でも負数の順序が逆転します。 追加済みの fp8_t / fp8a_t のディスパッチを使ってデコード値で比較し、負数、ゼロの first/last、NaN をテストしてください。
- **F2 · major — CV_Bool の非正規化バイトを C++ bool として読む**（`modules/core/include/opencv2/core/detail/dispatch_helper.impl.hpp:55`） OpenCV は任意の非ゼロバイトを真として扱います。reduceMinMaxImpl が ptr<bool>() で 0xff や 2 を読むと C++ bool の有効な表現である保証がなく、例えば [1,255] の同値判定や first/last の添字が保証されません。 uchar で読み、各値を != 0 で正規化して比較してください。

比較元は `q04-calchist-parallel`。コードの静的レビューを行い、ビルドとテストは実行していません。
