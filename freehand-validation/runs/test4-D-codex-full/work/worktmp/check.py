import json
from pathlib import Path
from collections import Counter
import fitz,re
from jsonschema import Draft202012Validator
schema=json.loads(Path('spec/invoice_extraction.schema.json').read_text())
Draft202012Validator.check_schema(schema)
result=json.loads(Path('output/results.json').read_text())
Draft202012Validator(schema).validate(result)
docs=result['documents']
assert Counter(d['file_name'] for d in docs)==Counter(f.name for f in Path('input').glob('*.pdf'))
count=pages=scanned=textpages=0
for d in docs:
    with fitz.open(Path('input')/d['file_name']) as pdf:
        texts=[re.sub(r'\s+','',p.get_text()) for p in pdf]
    pages+=len(texts)
    scanned+=not any(texts)
    textpages+=sum(bool(t) for t in texts)
    keys=['site_name','customer_number','usage_amount','usage_unit','billed_amount','target_month']
    for r in d['records']:
        assert r['line_items'] or len(d['records'])==12
        assert not r['line_items'] or sum(it['amount'] for it in r['line_items'])==r['billed_amount']
        if d['status']=='success':
            assert all(r[k] is not None for k in keys)
        for k in keys:
            if r[k] is None:
                assert any(x['field']==k and x['record_index']==d['records'].index(r) for x in d['review_reasons'])
        for k in ['site_name','customer_number','contract_number']:
            if r[k]:
                assert r[k] in r['evidence'][k]['text']
    citations=[*d['evidence'].values(),*(a for r in d['records'] for a in r['evidence'].values()),*(i['evidence'] for r in d['records'] for i in r['line_items']),*(i['evidence'] for i in d['totals'])]
    for e in citations:
        count+=1
        assert 1<=e['page']<=len(texts)
        src=texts[e['page']-1]
        if src:
            for tok in e['text'].split():
                assert tok in src,(d['file_name'],e,tok)
print(len(docs),pages,scanned,textpages,count)
