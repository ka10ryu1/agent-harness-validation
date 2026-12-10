# q10-mixed-depth-add-sub

CPU の同じ符号の64ビット整数出力には、q08 の飽和カーネルを使って低位ビットを保存できます。ただし差分の promote2 は加減算専用ではなく、また OpenCL は別の型解決を使います。

- **pow/hypot/atan2 の混合整数演算を double から float に落とす**（`modules/core/src/arithm_expr.cpp:213`、major）: emitBinary はこれらの演算で base==CV_64F のときだけ double を選びます。例えば texpr の hypot に 64S の16777217と32S の0を渡すと、以前の64F計算では元の大きさが保てたのに、新しい base=64S は32F経路となり入力の時点で16777216に丸められます。 整数昇格を ADD/SUB の作業型選択に限定するか、浮動小数点演算側の精度決定を別にして回帰テストを追加してください。
- **UMat の混合深度加減算には新しい昇格規則が届かない**（`modules/core/src/arithm_expr.cpp:214`、major）: arithm_op_ocl は emitBinary を使わず、dtype 指定時も coerceTypes で 64S と32S を64Fに昇格します。2^53超の有効ビットが落ちる問題が残ります。dtype 省略時には異種配列を明示的に拒否するため、追加テストの自動推論も UMat では成立しません。 該当する組合せを CPU に戻すか、OpenCL の型推論と整数カーネルを q08 を含めて揃え、UMat でも検証してください。

**判断：変更の適用範囲とバックエンド間の整合を修正してからマージ。**

直前のキュー状態との静的比較によるレビューです。ビルド・テストは未実行です。
