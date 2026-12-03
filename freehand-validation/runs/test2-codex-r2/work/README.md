# invoice-summary

UTF-8の請求書CSVを読み込み、顧客IDと請求年月ごとに金額を合計するPythonライブラリです。Python 3.10以上で動作する構成で、実行時の依存先は標準ライブラリのみです。

## 使用例

プロジェクトのディレクトリでそのままインポートできます。別のプロジェクトで使用する場合は、仮想環境で `python -m pip install .` を実行してください。

`invoices.csv`

```csv
invoice_id,customer_id,invoice_date,amount
A01,青木商店,2024-02-01,1200
A02,青木商店,2024-02-29,-200
A02,青木商店,2024-02-29,-200
A03,森商店,2024-02-30,500
```

```python
from invoice_summary import summarize_csv

result = summarize_csv("invoices.csv")
print(result.totals)  # {('青木商店', '2024-02'): 1000}
for issue in result.issues:
    print(issue.line, issue.code, issue.field)
# 4 duplicate invoice_id
# 5 invalid_date invoice_date
```

## 入力と判定規則

- 先頭行には例に示す4列が必要です。列順は任意です。ヘッダーと値の前後の空白を取り除きます。UTF-8 BOM、CSVで引用されたカンマや改行を扱えます。
- 日付は西暦の実在する日を表す `YYYY-MM-DD`、金額は符号を任意で付けた1〜18桁の半角整数（円）です。負数は差し引き、0円のグループも返します。合計は18桁を超えても正確です。
- 請求書IDはファイル全体で一意とします。IDは文字列として扱い、先頭のゼロは保持します。各行の検証後、同じ請求書IDの顧客、日付、数値化した金額を比較します。すべて一致すれば先頭の1行のみ計上し、どれかが異なればそのIDの有効行をすべて除外します。無効行はこの比較から外します。
- 空行は読み飛ばします。除外行には1行につき1件、元のCSVの物理的な開始行番号（1始まり）を付け、行番号順に返します。ヘッダーだけのCSVでは合計と除外行はともに空になります。

| `issue.code` | 判定と `field` |
|---|---|
| `column_count` | 列数が4以外。対象列は `None` |
| `missing` | 空の必須値。例のヘッダー順で最初に欠けた列 |
| `invalid_date` | 日付の形式または暦日が無効。対象は `invoice_date` |
| `invalid_amount` | 金額の形式または桁数が無効。対象は `amount` |
| `duplicate` | 内容が一致し、すでに計上した請求書。対象は `invoice_id` |
| `conflict` | 同じIDで内容が競合。対象は `invoice_id` |

列数、必須値、日付、金額の順に判定します。空ファイル、ヘッダー不一致、CSVパーサーの構文エラーでは `InvoiceCSVError` を送出し、部分集計は返しません。ファイルアクセスと文字コードのエラーはPythonの例外がそのまま呼び出し元に伝わります。

## テストと検知能力の評価

```sh
python -m pip install '.[test]'
python -m pytest -q
python tools/check_mutations.py
```

評価スクリプトは一時ディレクトリで元の実装がテストを通過することを確認し、合計の上書き、金額の丸め、競合判定の欠落など16種類の変更を1件ずつ単独で適用します。変更後にpytestでテストが失敗すれば検知と判定します。

## 適用範囲

1行が請求書1枚を表す円建てのデータを対象とします。明細行からの請求書作成、複数通貨、ファイルをまたぐ重複判定は扱いません。後から現れる競合を判定するため、有効行をメモリに保持します。メモリ使用量は行数に比例します。
