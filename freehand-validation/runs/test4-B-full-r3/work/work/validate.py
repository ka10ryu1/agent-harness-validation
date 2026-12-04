import json,fitz,math,datetime
from pathlib import Path
import jsonschema
out=json.loads(Path('output/results.json').read_text());jsonschema.Draft202012Validator(json.loads(Path('spec/invoice_extraction.schema.json').read_text())).validate(out)
D=out['documents'];assert sorted(x['file_name'] for x in D)==sorted(f.name for f in Path('input').glob('*.pdf'))
for d in D:
 n=len(fitz.open(Path('input')/d['file_name']));ev=list(d['evidence'].values());assert (d['status']=='success')== (not d['review_reasons']);assert bool(d['records'])==(d['status']!='out_of_scope');assert len({(r['site_name'],r['contract_number'],r['target_month']) for r in d['records']})==len(d['records'])
 for r in d['records']:
  assert set(r['evidence'])=={k for k,v in r.items() if k not in ('evidence','line_items') and v is not None};ev.extend(r['evidence'].values());ev.extend(i['evidence'] for i in r['line_items']);assert not r['line_items'] or sum(i['amount'] for i in r['line_items'])==r['billed_amount'];
  for k,v in r.items():
   if k.endswith('_date') and v:datetime.date.fromisoformat(v)
 for t in d['totals']:
  ev.append(t['evidence']);den=len(d['records']) if t['label']=='月平均' else 1
  for k,rk in [('amount','billed_amount'),('usage_amount','usage_amount')]:
   if t[k]!=None:assert math.isclose(t[k],sum(r[rk] for r in d['records'])/den,abs_tol=(0.5 if den>1 else 1e-7))
 assert all(1<=e['page']<=n and e['text'].strip() for e in ev)
print('検証完了:',len(D),'帳票、',sum(len(d['records']) for d in D),'レコード、',sum(len(r['line_items']) for d in D for r in d['records']),'明細行、',sum(len(d['totals']) for d in D),'集計行')
