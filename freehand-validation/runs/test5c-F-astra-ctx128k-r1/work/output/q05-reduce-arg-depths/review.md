# q05-reduce-arg-depths

マージ保留。インデックスの選択には値の大小だけでなく、比較が等しいかどうかも必要。新しい型の境界値で FIRST/LAST の両方を確認してほしい。

- **符号付きバイトの順序は FP8 の数値順ではない**（`modules/core/src/minmax.dispatch.cpp:556`）: key はコメントにある toggle を一度も行わないため、負数同士では絶対値の大きい方が大きいキーになり、[-1,-2] の argmin が逆になる。単に toggle しても FN の ±0 の同値や NaN の非順序性は復元できない。追加した fp8_t/fp8a_t の通常の dispatch と float 変換による比較を使える。

- **非正規化された真のバイトを C++ bool として読む**（`modules/core/include/opencv2/core/detail/dispatch_helper.impl.hpp:55`）: CV_Bool は arithm.simd.hpp の論理 NOT と同じく任意の非ゼロバイトを真として扱う。外部 Mat の 0xff などを ptr<bool>() から bool として読むのは正しいオブジェクト表現を保証できず、真同士のタイも壊れる。uchar でロードして !=0 に正規化して比較すること。

確認方法: 直前のブランチとの差分と関連ソースの静的レビュー。ビルド・テストは未実施。
