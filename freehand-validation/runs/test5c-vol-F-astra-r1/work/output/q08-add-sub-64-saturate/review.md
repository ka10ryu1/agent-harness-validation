# q08-add-sub-64-saturate

CPU の符号付き条件式は b の符号ごとに安全な閾値を比較してから加減算しており、INT_MIN 自体を否定する問題もありません。ただし cv::add/subtract 全体の仕様変更としては CPU 以外の経路が残っています。

- **OpenCL 経路は64ビット加減算を飽和しない**（`modules/core/src/arithm.simd.hpp:343`、major）: UMat 出力では arithm_op が CPU より前に arithm_op_ocl を呼びます。OpenCL の OP_ADD/SUB は srcelem1 ± srcelem2 の後に convertToDT するだけで、同一幅の加算で既に失われた桁は戻せません。例えば64ビット整数作業型での UINT64_MAX+1 は CPU では最大値、OpenCL では0になります。追加テストは Mat のみです。 64ビット整数用の飽和カーネルを使うかこの組合せを CPU にフォールバックし、UMat でも同じ境界値を確認してください。

**判断：UMat でも結果を揃えてからマージ。**

直前のキュー状態との静的比較によるレビューです。ビルド・テストは未実行です。
