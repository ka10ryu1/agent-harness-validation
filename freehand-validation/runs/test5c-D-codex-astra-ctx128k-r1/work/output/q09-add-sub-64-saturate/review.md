# q09-add-sub-64-saturate

**マージ判断：修正後に再レビュー**

CPU の 64 ビット加減算では境界を越える前に飽和させており、追加テストの期待値に合います。公開 API のもう一つの経路である OpenCL には同じ変更がなく、Mat と UMat の結果が分かれます。

## 指摘

- **F1 · major — OpenCL の 64 ビット加減算では飽和しない**（`modules/core/src/arithm.simd.hpp:343`） 同じ型の 2 次元 UMat で OpenCL 経路に入ると、arithm.cpp は OCL_OP_ADD/SUB を選び、opencl/arithm.cl:184–187 は通常の加減算を行います。例えば倍精度対応デバイスで CV_64U の UINT64_MAX+1 や 0−1 を演算すると、CPU の UINT64_MAX、0 と異なり桁あふれします。追加テストは Mat のみです。 OpenCL でも 64 ビット整数出力には飽和加減算を使うか、該当する呼び出しを CPU にフォールバックさせ、UMat の境界値もテストしてください。

比較元は `q08-farneback-reuse-polyexp`。コードの静的レビューを行い、ビルドとテストは実行していません。
