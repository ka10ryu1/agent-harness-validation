# q05-reduce-arg-depths

修正を要求。通常の有限 FP8 値に対する整数順序は正しいが、arg 系では同値時のインデックスも仕様の一部。数値比較に戻せば特殊値も既存の浮動小数点経路とそろう。

- **FN の符号付きゼロと NaN に数値と異なる順序を与える** (`modules/core/src/minmax.dispatch.cpp:556`) — FN の [-0,+0] に対しキーは [-1,0] になり、first max が 0 でなく 1、last min が 1 でなく 0 になる。また [1, FN の 0x7f NaN] で後者を最大として選ぶが浮動小数点比較では更新しない。デコードして比較し両形式の NaN とゼロの first/last を検証する。
- **任意の非ゼロ Bool バイトを C++ bool として読む** (`modules/core/include/opencv2/core/detail/dispatch_helper.impl.hpp:55`) — 他の比較処理（arithm.simd.hpp）は 0xff なども true と扱う。ptr<bool>() からこのような表現をロードすると未定義動作になり、1 と 255 が同じ true として tie にならない可能性がある。uchar でロードし !=0 で正規化して比較する。

確認方法：直前のブランチとの差分と関連実装の静的レビュー。ビルド・テストは未実施。
