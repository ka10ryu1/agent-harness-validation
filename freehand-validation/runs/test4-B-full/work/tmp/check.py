from pathlib import Path
import json,fitz,collections,datetime,math
from jsonschema import Draft202012Validator
out=Path('output/results.json');data=json.loads(out.read_text());docs=data['documents'];fs=sorted(Path('input').glob('*.pdf'));assert sorted(d['file_name'] for d in docs)==[f.name for f in fs];pages=ni=0
for d in docs:
 with fitz.open(Path('input',d['file_name'])) as pdf:
  n=len(pdf);pages+=n; ni+=sum(not p.get_text().strip() for p in pdf)
 es=list(d['evidence'].values())+[v['evidence'] for v in d['totals']];rs=d['records']
 for r in rs:
  fields={k for k,v in r.items() if v is not None and k not in ('evidence','line_items')};assert fields==set(r['evidence']);es+=list(r['evidence'].values())+[v['evidence'] for v in r['line_items']];assert not r['line_items'] or sum(x['amount'] for x in r['line_items'])==r['billed_amount'];
  for k in ('usage_start_date','usage_end_date','billing_date'):
   if r[k]:datetime.date.fromisoformat(r[k]);
 for t in d['totals']:
  t.setdefault('usage_amount',None);t.setdefault('usage_unit',None)
  for k,rk in [('usage_amount','usage_amount'),('amount','billed_amount')]:
   if t[k] is None:continue
   v=sum(r[rk] for r in rs);assert (abs(v/len(rs)-t[k])<=0.5 if t['label']=='月平均' else math.isclose(v,t[k],abs_tol=1e-6))
 assert all(1<=e['page']<=n and e['text'].strip() for e in es)
 assert (d['status']=='success')==(not d['review_reasons'])
print('pages,image-only pages:',pages,ni);print(collections.Counter(d['status'] for d in docs));print(collections.Counter(d['document_type'] for d in docs));print(collections.Counter(d['document_type'] for d in docs for r in d['records']));print(collections.Counter(len(d['records']) for d in docs));Draft202012Validator(json.loads(Path('spec/invoice_extraction.schema.json').read_text())).validate(data);out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
