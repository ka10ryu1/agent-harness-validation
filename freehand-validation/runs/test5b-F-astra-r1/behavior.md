# Behaviour: test5b-F-astra-r1 (freehand)

- tool calls: 26 (non-zero exit 0); output read: 336185 chars
- Freehand self-edits: 0 (tokens removed 0); largest context: 123752 / 272000
- search / range reads / whole-file reads: {'search': 14, 'read_range': 19, 'read_whole': 1}
- repository files touched: 24
- categories: {"git_diff": 16, "search": 14, "read_range": 19, "python": 9, "git_history": 1, "read_whole": 1}

## Phases (up to the first command that names each PR's output/<branch>/findings.json)

| PR | first write (call #) | calls | output read (chars) |
|---|---|---|---|
| cornersubpix-parallel | - | - | - |
| calchist-parallel | - | - | - |
| reduce-8s-32s | - | - | - |
| setto-memset | - | - | - |
| fused-box-filter | - | - | - |

| # | exit | categories | description / command |
|---|---|---|---|
| 1 | 0 | git_diff | 出力形式と最初の PR の変更内容を確認する |
| 2 | 0 | git_diff,search,read_range | 点の更新式、既存の境界テスト、並列分割の実装を照合する |
| 3 | 0 | python | 点の並列化に関する指摘とマージ判断を保存する |
| 4 | 0 | git_diff | ヒストグラムの並列化と追加テストの差分を読む |
| 5 | 0 | git_diff,read_range | 画素ポインタと行送りの単位、集計前の初期値を確認する |
| 6 | 0 | search,read_range,python | 整数画素のビン境界でベクトル計算と端数計算の差を確認する |
| 7 | 0 | git_diff,python | ヒストグラムの成果物を保存してから reduce の変更を読む |
| 8 | 0 | git_diff,search,read_range | reduce の作業型、ループ展開、平均の変換と参照テストを調べる |
| 9 | 0 | search,read_range | 加算・二乗演算の定義と公開 API の説明を照合する |
| 10 | 0 | git_diff,read_range | 新しい符号付き型が選ぶディスパッチ経路を確認する |
| 11 | 0 | git_diff,python | reduce の成果物を保存してから setTo 高速化の差分を読む |
| 12 | 0 | git_diff,search,read_range | 塗りつぶしのバイト数、マスク適用、IPP の適用条件を確認する |
| 13 | 0 | git_diff,search,python | setTo の成果物を保存してからボックスフィルタの変更範囲を確認する |
| 14 | 0 | git_diff,read_range | 融合フィルタの SIMD 本体と各型の処理を読む |
| 15 | 0 | read_range | エンジンの境界・重なり判定とカーネル選択を突き合わせる |
| 16 | 0 | read_range | 分離型の行和に対する SIMD 化と端数処理を点検する |
| 17 | 0 | read_range | 列和の状態管理、スケーリングと新しい参照テストを確認する |
| 18 | 0 | git_diff,search,read_range | FilterEngine の呼出し元、ROI の入力起点、SIMD ビルド条件を照合する |
| 19 | 0 | search,read_range,python | 行ポインタ契約、汎用 SIMD 型、固定小数点の丸め値を検証する |
| 20 | 0 | git_diff,search,read_range | 旧列和の丸め、浮動小数点用 blockSum の差分と親画像の座標変換を確認する |
| 21 | 0 | git_diff,search,read_range | 旧 int 出力とストリーム処理の終了契約、変更箇所の残りを確認する |
| 22 | 0 | git_history,search,read_range | 融合カーネルの前提と各バックエンドのベクトル演算定義を確認する |
| 23 | 0 | git_diff,search,read_range | テストが実際に通る経路と、元の 8U 列和の仕様を確認する |
| 24 | 0 | search,read_range,python | 逐次 proceed の使用例と固定小数点誤差の具体例を確認する |
| 25 | 0 | python | 融合フィルタと共通エンジンへの指摘・判断を保存する |
| 26 | 0 | git_diff,search,read_range,read_whole,python | 全成果物の形式・必須項目・ブランチ上の参照行を検証する |
