# q16-filter-tiles-nstripes

**マージ判断：修正後に再レビュー**

ストライプ数を変える差分に、重なる入出力で複製する画素範囲の縮小が含まれます。後者はフィルター結果を変えるため、スケジューリングの変更と独立に直す必要があります。

## 指摘

- **F1 · major — 重複する非 isolated ROI でカーネルが参照する親画像を失う**（`modules/imgproc/src/filter.simd.hpp:563`） タイル処理は 420–432 行目で locateROI と adjustROI を使い、アンカーに応じて ROI 外の画素まで読みます。ROI だけを clone すると新しい画像の端で境界補間します。例えば大きな親画像の内側にある ROI をその場で平滑化すると、ROI 周囲の親画素が結果に反映されず、別バッファへの出力と異なります。 従来どおり周辺画素を含めて複製し、その中の ROI を invoker に渡してください。十分に大きい ROI で in-place と out-of-place の境界画素を比較してください。
- **F2 · minor — ストライプと実行スレッドの対応は保証されない**（`modules/imgproc/src/filter.simd.hpp:576`） parallel.cpp の ParallelLoopBodyWrapper はストライプ番号を連続 Range に変換しますが、どのスレッドがどの Range を取るかはバックエンドのスケジューラが決めます。nthreads を渡しても個々のスレッドに連続タイルが割り当てられる保証はありません。 コメントはストライプごとに連続するタイル数を増やす意図に合わせてください。

比較元は `q15-findnonzero-1d`。コードの静的レビューを行い、ビルドとテストは実行していません。
