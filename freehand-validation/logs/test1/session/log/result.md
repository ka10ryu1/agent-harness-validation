# done

`/work/csv_summary.py` に、Python標準ライブラリだけで動くCLIツールを作成しました。`--column` で列名を指定すると、既定では値ごとの件数を、`--mode numeric` を付けると合計・平均・最小・最大をJSONで出力します。

```sh
cd /work
python3 csv_summary.py examples/sales.csv --column 分類
python3 csv_summary.py examples/sales.csv --column 金額 --mode numeric
```

サンプルCSVで両方のコマンドを実行し、分類は「文具」2件・「飲料」2件、金額は合計700・平均175・最小100・最大250になりました。どちらの列も空欄1件は集計から除外し、JSONの `missing` に記録しています。

**自動テストは5件すべて成功しました。** `tests/test_cli.py` では集計結果に加え、空データ、存在しない列、不正な数値なども確認しています。使い方は `README.md` にまとめました。
