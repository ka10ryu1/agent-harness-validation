# q11-cornersubpix-parallel

通常の画像と独立した点配列なら、窓バッファをタスク内に置き、点ごとの計算順を維持できている。入出力が重なる場合の並列化だけは防いでからマージしたい。

- **点配列と入力画像が同じ領域にある場合に読み書きが競合する** (`modules/imgproc/src/cornersubpix.cpp:104`) — 例えば CV_32FC1 画像の一部を N×2 の連続 Mat として渡すと checkVector(2,CV_32F) を満たす。各点の書き戻しが別タスクの getRectSubPix の読んでいる画像領域と重なり得る。重複時は入力を退避するか直列化する。
- **速度測定の準備で特徴点検出を再実装している** (`modules/imgproc/perf/perf_cornersubpix.cpp:8`) — 測りたい処理は cornerSubPix だが固有値・膨張・候補ソートを別に保守する必要がある。既存 goodFeaturesToTrack または固定の初期点列で準備を簡素化できる。

確認方法：直前のブランチとの差分と関連実装の静的レビュー。ビルド・テストは未実施。
