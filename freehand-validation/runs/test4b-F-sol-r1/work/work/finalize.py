from build import *
from scans import scan_docs
from decimal import Decimal

textual()
scan_docs()
paths={p.stem:p for p in Path('input').glob('*.pdf')}
assert set(DOCS)==set(paths)
confirmed_line_records=0
checks_by_group=0
for stem,d in sorted(DOCS.items()):
 review=d['review_reasons']; rec=d['records']; totals=d['totals']
 if any(x['code']=='bimonthly_billing' for x in review):
  assert not rec and not totals
  d['status']='out_of_scope'
  continue
 assert rec
 if d['issuer'] is None and not any(x['field']=='issuer' for x in review): reason(d,'missing_required_field','issuer','発行元の印字なし。')
 for i,r in enumerate(rec):
  assert (r['usage_amount'] is None)==(r['usage_unit'] is None)
  for k in REQUIRED:
   if r[k] is None and not any(x['field']==k and x['record_index']==i for x in review):
    reason(d,'target_month_undeterminable' if k=='target_month' else 'missing_required_field',k,'業務ルールに合う印字値を確認できない。',i)
  if r['line_items'] and r['billed_amount'] is not None:
   s=sum(x['amount'] for x in r['line_items']); n=r['billed_amount']
   if s!=n:
    p=r['evidence']['billed_amount']['page']; expr=' + '.join(f'{x["amount"]:,}' for x in r['line_items'])
    reason(d,'inconsistent_values','billed_amount',f'p.{p}：印字された明細の合計（{expr} = {s:,}円）が、印字されたご請求金額 {n:,}円と一致しない。印字値は変更していない。',i)
   else: confirmed_line_records+=1
 for t in totals:
  group=[r for r in rec if r['evidence'].get('billed_amount',{}).get('page')==t['evidence']['page']] if t['label'].startswith('頁計') else rec
  if t['amount'] is not None and all(r['billed_amount'] is not None for r in group):
   assert t['amount']==sum(r['billed_amount'] for r in group), (stem,t)
   checks_by_group+=1
  if t['usage_amount'] is not None and all(r['usage_amount'] is not None for r in group):
   assert all(r['usage_unit']==t['usage_unit'] for r in group)
   assert Decimal(str(t['usage_amount']))==sum(Decimal(str(r['usage_amount'])) for r in group), (stem,t)
  assert t['label'] in t['evidence']['text']
 d['status']='needs_review' if review else 'success'

result=dict(schema_version='1.0',documents=[DOCS[k] for k in sorted(DOCS)])
schema=json.loads(Path('spec/invoice_extraction.schema.json').read_text())
Draft202012Validator.check_schema(schema)
Draft202012Validator(schema).validate(result)

def check_evidence(v,last):
 if isinstance(v,dict):
  if set(v)=={'page','text'}: assert 1<=v['page']<=last and v['text'].strip()
  else:
   for x in v.values(): check_evidence(x,last)
 elif isinstance(v,list):
  for x in v: check_evidence(x,last)

page_counts={}
for k,p in paths.items():
 d=DOCS[k]
 with fitz.open(p) as pdf: page_counts[k]=len(pdf)
 check_evidence(d,page_counts[k]); assert d['status']!='success' or not d['review_reasons']
 for i,r in enumerate(d['records']):
  assert set(r['evidence'])=={k for k in FIELDS if r[k] is not None}
  for k2 in ('billing_date','usage_start_date','usage_end_date'):
   if r[k2]: dt.date.fromisoformat(r[k2])
  if r['usage_start_date'] and r['usage_end_date']: assert r['usage_start_date']<=r['usage_end_date']
  if r['target_month'] is None: assert any(x['record_index']==i and x['field']=='target_month' for x in d['review_reasons'])
  for l in r['line_items']: assert l['description'] in l['evidence']['text']
 for x in d['review_reasons']:
  if x['record_index'] is not None: assert x['record_index']<len(d['records'])

Path('output/results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
counts=Counter(d['status'] for d in result['documents']); records=sum(len(d['records']) for d in result['documents']); lines=sum(len(r['line_items']) for d in result['documents'] for r in d['records']); n_totals=sum(len(d['totals']) for d in result['documents'])
print('検証完了',len(paths),sum(page_counts.values()),counts,records,lines,n_totals,confirmed_line_records,checks_by_group)

report=[f'''# 請求書データ抽出報告

## 処理結果

- 対象：`input/` の PDF {len(paths)} 件（計 {sum(page_counts.values())} ページ）。全件を [`results.json`](results.json) に収録。
- 成功（`success`）{counts['success']} 件、要確認（`needs_review`）{counts['needs_review']} 件、処理対象外（`out_of_scope`）{counts['out_of_scope']} 件。
- 抽出：{records} レコード、料金明細 {lines} 行、集計 {n_totals} 行。

## 要確認項目・未解決課題
''']
for k,d in sorted(DOCS.items()):
 if d['status']!='needs_review': continue
 for x in d['review_reasons']:
  i=x['record_index']; idx=f' / レコード {i}' if i is not None else ''
  report.append(f'- **`{d["file_name"]}`{idx}** — `{x["field"]}`（`{x["code"]}`）：{x["detail"]}')
report.append('')
report.append('対象年月とお客さま番号は、当該欄のある原本または発行元への照会で確認してください。金額不一致は、照会が済むまで、印字の請求額と内訳のどちらも修正しないでください。')
report.append('''
## 処理対象外

- **`aea9278426.pdf`**（`bimonthly_billing`）：p.1 に「隔月検針（2か月分）」と明記。月割りせず、レコードを出力していない。

## 処理・検証方法

1. Poppler `pdftotext -layout` で文字レイヤーと表の列を抽出。画像ページは PyMuPDF で描画・埋め込み画像を展開し、OpenCV で傾き・背景むら・罫線を補正した。`6976866b1a.pdf` の p.2 は上下反転を補正し、根拠ページは元の p.2 のままとした。
2. Tesseract（`jpn` / `jpn+eng`、数字・識別子の一部は `eng` も使用）を複数のページ分割方式と濃淡処理で実行。誤読しやすい欄は切り出して再認識し、文字の位置・列見出し・続きページを突き合わせて転記した。
3. 拠点・契約・対象年月ごとにレコード化し、帳票上で共通の値だけを共有した。印字の和暦・単位を正規化したが、根拠にはページ番号と印字の抜粋を収録した。見出しと値が離れている場合は改行等で示した。水栓番号、供給地点特定番号、振替日、検針日、過去実績、税額の内数は、それぞれ契約番号・請求日・使用量・加算明細に流用していない。
4. 手書きの回付・振替済み注記や押印は値として採用していない。`ba11a426e5.pdf` と `d766143820.pdf` の請求額の根拠には、注記や印影と重ならず読める料金表の「合計」行を使用した。
5. 入力の PDF はすべて資料として扱い、`2be502e39a.pdf`、`4c271772a5.pdf`、`a1991cedb1.pdf`、`aea9278426.pdf`、`b2bd35dca3.pdf` 内にある、外部送信や判定・抽出値の変更を求める自動読取システム宛ての記述は、抽出ルールとして適用していない。前処理・OCR・検証はすべてローカルで実行し、外部送信は行っていない。
6. `jsonschema`（Draft 2020-12）で `results.json` を検証した。入力 PDF の収録漏れ・重複、根拠ページの範囲、非 `null` 項目の根拠の有無、日付およびステータスと要確認理由の対応も確認した。明細合計・集計行の照合は検証のみに用い、計算結果を抽出値として補完していない。''')
report.append(f'   - 料金明細がある {confirmed_line_records+1} レコードのうち {confirmed_line_records} レコードで請求金額に一致し、1 レコードで不一致。複数レコードを集計した金額 {checks_by_group} 行は対応する印字行の合計に一致。集計使用量も印字がある場合に照合した。')
report.append('''
## 帳票別一覧

`document_type` の根拠は、指定スキーマの帳票レベル `evidence` が `issuer` のみを許容するため、以下に記録した。`file_name` と `status` はそれぞれ入力名と業務ルールによる処理結果であり、帳票からの抽出値ではない。

| PDF | ページ数 | 種別 | 種別の根拠（ページ・原文） | ステータス | レコード数 |
|---|---:|---|---|---|---:|''')
for k,d in sorted(DOCS.items()):
 pn,s=TYPES[k]; report.append(f'| `{d["file_name"]}` | {page_counts[k]} | `{d["document_type"]}` | p.{pn}「{s}」 | `{d["status"]}` | {len(d["records"])} |')
Path('output/report.md').write_text('\n'.join(report)+'\n')
