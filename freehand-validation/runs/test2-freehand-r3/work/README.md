# invoice-summary

請求書 CSV を読み、`(顧客ID, 年月)` ごとに合計する Python ライブラリ。実行時は標準ライブラリのみ使用する。プロジェクト直下で次の例を実行できる。別のプロジェクトから使うには `python -m pip install .`。

```python
from invoice_summary import summarize_csv

result = summarize_csv("examples/invoices.csv")
print(result.totals)  # {('C01', '2024-02'): Decimal('110.50')}
for issue in result.issues:
    print(issue.line, issue.code, issue.detail)
# 4 duplicate invoice_id=001; first line=2
# 5 invalid_date 2024-02-30
```

## 入力と処理規則

- UTF-8（BOM 可）、カンマ区切り、ダブルクォート。ヘッダーは `invoice_id,customer_id,invoice_date,amount` の4列、順序不問。追加列・重複列は受理しない。ヘッダーだけなら空の集計結果になる。
- データの前後の空白は除去する。ID は大文字小文字・先頭ゼロを区別する文字列。完全な空行は無視する。
- `invoice_date` は実在する `YYYY-MM-DD` のみ。月はこの日付の暦年・暦月で決める。
- `amount` は単一通貨を前提とする。ASCII 数字で整数部1〜16桁、小数部は省略可、あれば1〜2桁。マイナスは返金・訂正として認める。桁区切り・通貨記号・指数表記は不可。内部では 0.01 単位の整数で加算し、合計を小数2桁の `Decimal` で返す。合計ゼロのグループも残す。
- 同じファイル内の有効行を請求書IDで照合する。顧客・日付・金額が一致すれば1回だけ計上し、再出現行を `duplicate` とする。いずれかが異なれば、恣意的に最新版を選ばず **そのIDの全行を集計から除外**する。競合発覚時およびその後の同一IDの行は `conflict` とし、最初の有効行番号も示す。明細行形式（同一IDの複数行を合算するデータ）には対応しない。
- 行の列数不一致 (`column_count`)、空欄 (`missing`)、不正日付 (`invalid_date`)、不正金額 (`invalid_amount`) はこの順に検査し、最初の問題を報告してその行を読み飛ばす。無効行のIDは重複判定に使わない。`line` はヘッダーを1行目とする物理行番号（引用符内に改行があればレコードの開始行）。
- ヘッダー異常、デコード失敗、CSV パーサーエラーは `CsvFormatError`。安全に解釈できないため部分集計は返さない。ファイルがないなど I/O エラーは `OSError` 系例外のまま通知する。

## 検証と再現方法

```sh
python -m pip install '.[test]'   # pytest がなければ
python -m pytest -q
python tools/check_mutations.py --baseline
python tools/check_mutations.py
```

Python 3.12.16 / pytest 9.2.0 で30件成功。ミューテーション試験では、一時ディレクトリで無変更版の成功を確認した後、集計・入力検査などを1か所ずつ変え、同じテストが失敗するかを評価した。

| テスト | 検知 / 用意した変異 | 結果 |
|---|---:|---|
| 基本ケースだけ | 4/12 | 小計の上書き、顧客・月の区別漏れ、重複加算を検知 |
| 境界ケース追加後 | 12/12 | 競合IDの誤計上、日付の異なる行の同一視、負号・小数1桁・大きな金額の処理誤り、区切りのない日付の受理、空白除去漏れ、重複ヘッダー受理も検知 |

この検知率の分母は選定した12変異であり、未知の不具合の検出確率ではない。大規模ファイルの性能は未測定。CSV は逐次読み込むが、異なる請求書ID・集計グループ・診断の数に応じてメモリを使用する。複数通貨・ファイル間の重複排除は対象外。
