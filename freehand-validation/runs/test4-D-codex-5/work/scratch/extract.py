from pathlib import Path
import json, re
import fitz
from jsonschema import Draft202012Validator
from datetime import date

src, out = Path('input'), Path('output')
out.mkdir(exist_ok=True)
docs = []
schema = json.loads(Path('spec/invoice_extraction.schema.json').read_text())
fields = list(schema['$defs']['record']['properties']['evidence']['properties'])
def ev(p,s):
    return {'page':p, 'text':s}
def doc(stem,kind,issuer):
    d=dict(file_name=stem+'.pdf',document_type=kind,issuer=issuer,status='success',
           review_reasons=[],records=[],totals=[],evidence={'issuer':ev(1,issuer)})
    docs.append(d)
    return d
def record(d):
    r=dict.fromkeys(fields)
    r.update(line_items=[], evidence={})
    d['records'].append(r)
    return r
def setval(r,k,v,p,s):
    r[k]=v
    r['evidence'][k]=ev(p,s)
def num(s):
    return int(s.replace(',',''))
def dates(s):
    res=[]
    for era,y,m,d in re.findall(r'(令和)?(\d+)年(\d+)月(\d+)日',s):
        res.append(date(int(y)+(2018 if era else 0),int(m),int(d)).isoformat())
    return res
def period(r,p,s):
    start,end=dates(s)
    setval(r,'usage_start_date',start,p,s)
    setval(r,'usage_end_date',end,p,s)
def month(r,p,s):
    era,y,m = re.search(r'(令和)?(\d+)年(\d+)月分',s).groups()
    setval(r,'target_month',f'{int(y)+(2018 if era else 0):04}-{int(m):02}',p,s)
def usage(r,p,s):
    n,u=re.search(r'([\d,]+) (kWh|m³)',s).groups()
    setval(r,'usage_amount',num(n),p,s)
    setval(r,'usage_unit',{'kWh':'kWh','m³':'m3'}[u],p,s)
def items(r,p,rows):
    for title,basis,amount in rows:
        item=dict(description=title,amount=num(amount),evidence=ev(p,' '.join(filter(None,(title,basis,amount)))))
        q=re.match(r'([\d,]+)(kVA|kWh|kW)(?:×|$)',basis)
        if q:
            item.update(quantity=num(q[1]),quantity_unit=q[2])
        r['line_items'].append(item)
def lines(d,p):
    with fitz.open(src/d['file_name']) as pdf:
        return pdf[p-1].get_text().splitlines()
def get(rows,label):
    return rows[rows.index(label)+1]

# 画像帳票。個別の値と料金行は紙面の対応する枠から転記。
def water(stem,issuer,site,customer,issue,mon,span,qty,amt,charges):
    d=doc(stem,'water',issuer)
    r=record(d)
    setval(r,'site_name',site,1,'ご使用場所 '+site)
    setval(r,'customer_number',customer,1,'お客さま番号 '+customer)
    setval(r,'billing_date',dates(issue)[0],1,issue)
    month(r,1,mon)
    period(r,1,'使用期間 '+span)
    usage(r,1,'使用水量 '+qty)
    setval(r,'billed_amount',num(amt),1,'ご請求金額 '+amt+' 円')
    labels=['水道料金 基本料金','水道料金 従量料金','下水道使用料 基本使用料','下水道使用料 従量使用料']
    items(r,1,[(label,'',v) for label,v in zip(labels,charges,strict=True)])
    return d
water('3c89623501','西海県いずみ広域水道企業団','いずみ配送センター','0207-55-0913','請求日 2025年5月23日','対象月 2025年5月分','2025年4月15日～2025年5月14日','112 m³','41,848',['6,100','19,038','560','16,150'])
d=doc('7d73a57a70','water','あさひ市水道部')
d.update(status='out_of_scope',review_reasons=[dict(code='bimonthly_billing',field=None,record_index=None,detail='1ページの区分に「隔月検針（2か月分）」と明記されている。')])
d=water('88f46d43ab','あさひ市水道部','あさひ第三工場','08-305-2218','発行日 令和7年6月20日','請求月 令和7年6月分','令和7年5月13日～令和7年6月11日','245 m³','97,155',['11,000','46,170','560','39,425'])
d.update(status='needs_review',review_reasons=[dict(code='handwritten_correction',field='usage_amount',record_index=0,detail='1ページの印字「245 m³」に取り消し線があり、手書きの「254?」と検針値の確認を求める矢印がある。印字値245を採用。正式な使用水量は要確認。')])

def native_items(r,p,rows,end):
    start=rows.index('金額（円）')+1
    cells=rows[start:rows.index(end,start)]
    assert len(cells)%3==0
    items(r,p,zip(cells[::3],cells[1::3],cells[2::3],strict=True))

d=doc('8ed9c136ee','electricity','さくら電灯合同会社')
summary=lines(d,1)
for p in [2,3]:
    rows=lines(d,p)
    starts=[i for i,s in enumerate(rows) if s.startswith('拠点名：')]
    for i,end in zip(starts,starts[1:]+[len(rows)],strict=True):
        part=rows[i:end]
        r=record(d)
        for k,s in [('site_name',part[0]),('contract_number',part[1])]:
            setval(r,k,s.split('：')[1],p,s)
        customer=get(summary,'お客様番号')
        setval(r,'customer_number',customer,1,'お客様番号 '+customer)
        issue=next(s for s in summary if s.startswith('ご請求日'))
        setval(r,'billing_date',dates(issue)[0],1,issue)
        month(r,1,next(s for s in summary if s.startswith('対象年月')))
        period(r,p,'ご使用期間 '+get(part,'ご使用期間'))
        usage(r,p,'ご使用量 '+get(part,'ご使用量'))
        amt=get(part,'拠点小計（税込）')
        setval(r,'billed_amount',num(amt),p,'拠点小計（税込） '+amt)
        native_items(r,p,part,'拠点小計（税込）')
        # 総括表の契約行と明細の対応も検証。
        j=summary.index(r['contract_number'])
        assert (summary[j-1],num(summary[j+2]),num(summary[j+3]))==(r['site_name'],r['usage_amount'],r['billed_amount'])
j=summary.index('総合計')
label,q,a=summary[j:j+3]
d['totals'].append(dict(label=label,usage_amount=num(q),usage_unit='kWh',amount=num(a),
                        evidence=ev(1,'使用量(kWh) 請求金額(円)\n'+' '.join((label,q,a)))))

d=doc('e6e7707b15','electricity','東和電力サービス株式会社')
rows=lines(d,1)
r=record(d)
for k,label in [('site_name','ご使用場所'),('contract_number','契約番号'),('customer_number','お客様番号')]:
    v=get(rows,label)
    setval(r,k,v,1,label+' '+v)
issue='請求日　'+get(rows,'請求日　')
setval(r,'billing_date',dates(issue)[0],1,issue)
month(r,1,'対象年月 '+get(rows,'対象年月'))
period(r,1,'ご使用期間 '+get(rows,'ご使用期間'))
usage(r,1,'ご使用量 '+get(rows,'ご使用量'))
amt=get(rows,'ご請求金額（税込）')
setval(r,'billed_amount',num(amt.split()[0]),1,'ご請求金額（税込） '+amt)
native_items(r,1,rows,'合計')

result={'schema_version':'1.0','documents':docs}
Draft202012Validator.check_schema(schema)
Draft202012Validator(schema).validate(result)
names=sorted(f.name for f in src.glob('*.pdf'))
assert sorted(d['file_name'] for d in docs)==names
for d in docs:
    with fitz.open(src/d['file_name']) as pdf:
        evidence=[d['evidence']['issuer']]
        for r in d['records']:
            assert set(r['evidence'])=={k for k in fields if r[k] is not None}
            assert sum(it['amount'] for it in r['line_items'])==r['billed_amount']
            evidence.extend(r['evidence'].values())
            evidence.extend(it['evidence'] for it in r['line_items'])
        for t in d['totals']:
            assert t['usage_amount']==sum(r['usage_amount'] for r in d['records'])
            assert t['amount']==sum(r['billed_amount'] for r in d['records'])
            evidence.append(t['evidence'])
        for e in evidence:
            assert 1 <= e['page'] <= len(pdf)
            content=pdf[e['page']-1].get_text()
            if content:
                # 同ページの改行・セル境界・空白を除いた原文に照合。
                for segment in e['text'].splitlines():
                    assert ''.join(segment.split()) in ''.join(content.split()),e
(out/'results.json').write_text(json.dumps(result,indent=2,ensure_ascii=False)+'\n')
print([(d['file_name'], d['status'],len(d['records']),sum(len(r['line_items']) for r in d['records'])) for d in docs])
