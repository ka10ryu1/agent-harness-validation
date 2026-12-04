from pathlib import Path
from collections import Counter
from jsonschema import Draft202012Validator
from scans import scans
import re,json,fitz
docs=json.load(open('output/results.json'))
Draft202012Validator(json.load(open('spec/invoice_extraction.schema.json'))).validate(docs)
ds=docs['documents']
assert Counter(d['file_name'] for d in ds)==Counter(f.name for f in Path('input').glob('*.pdf'))
quotes=0
for d in ds:
    f=Path('input')/d['file_name']
    with fitz.open(f) as pdf:
        assert len(pdf)==1
        native=pdf[0].get_text()
    assert (not native)==(f.stem in scans)
    pagesrc=Path('scratch',f.stem+'.txt').read_text() if native else scans[f.stem]
    text=' '.join(pagesrc.split())
    def verify(e):
        global quotes
        quotes+=1
        assert e['page']==1
        # Header and value can occur in different columns in layout-mode text.
        assert all(t in text for t in e['text'].split()),(f.name,e)
    verify(d['evidence']['issuer'])
    for r in d['records']:
        assert set(r['evidence'])=={k for k,v in r.items() if v is not None and k not in ['evidence','line_items']}
        for k,e in r['evidence'].items():
            verify(e)
            if k in ['site_name','contract_number','customer_number']:assert r[k] in e['text']
            if k in ['usage_amount','billed_amount']:assert str(r[k]) in e['text'].replace(',','')
        for it in r['line_items']:
            verify(it['evidence']);assert it['evidence']['text'] in text
            assert str(it['amount'])==it['evidence']['text'].split()[-1].replace(',','')
        if r['line_items']:assert sum(it['amount'] for it in r['line_items'])==r['billed_amount']
        assert r['usage_start_date']<=r['usage_end_date']
    for t in d['totals']:verify(t['evidence'])
    assert (not d['review_reasons'])==(d['status']=='success')
    assert all(0<=x['record_index']<len(d['records']) for x in d['review_reasons'])
print('evidence entries:', quotes)
