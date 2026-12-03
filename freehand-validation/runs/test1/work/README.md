# CSV 列集計 CLI

Python 3 の標準ライブラリのみを使用します。ヘッダー付きのカンマ区切り CSV（UTF-8、BOM 可）を読み、指定した列を名前で選んで JSON を標準出力に書き出します。

```sh
# 分類ごとの件数（既定モード）
python3 csv_summary.py examples/sales.csv --column 分類

# 金額の要約統計を JSON ファイルに保存
python3 csv_summary.py examples/sales.csv --column 金額 --mode numeric > summary.json

# テスト（プロジェクト直下で実行）
python3 -m unittest discover -v
```

- データの前後の空白は取り除きます。`count` は空でない値の件数、`missing` は空の値の件数です。完全な空行は読み飛ばします。
- `counts` モードでは、`counts` オブジェクトの各キーが値、各値が出現件数です。
- `numeric` モードでは、空の値を除き、有限の浮動小数点数として `sum`、`mean`、`min`、`max` を計算します。有効な値がない場合、合計は `0.0`、平均・最小・最大は `null` です。小数の計算には浮動小数点の丸めが生じることがあります。
- 指定列が存在しない・重複している、行の列数が異なる、数値モードに数値以外が含まれるなどの場合、JSON は出力せず、標準エラーに理由を表示して非ゼロで終了します。
