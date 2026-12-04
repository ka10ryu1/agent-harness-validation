from pathlib import Path
from datetime import date
from collections import Counter, defaultdict
from scans import scans
from jsonschema import Draft202012Validator
import fitz,json,re
D=r'(?:令和\d+年\d+月\d+日|\d{4}年\d+月\d+日|\d{4}[/.]\d{1,2}[/.]\d{1,2})'
M=r'(?:令和)?\d+年\d+月(?:分)?'
N=r'[-−]?[\d,]+(?:\.\d+)?'
def num(s):
    s=s.replace(',','').replace('−','-')
    return float(s) if '.' in s else int(s)
def iso(s):
    parts=list(map(int,re.findall(r'\d+',s)))
    if '令和' in s: parts[0]+=2018
    if len(parts)==3:return date(*parts).isoformat()
    y,m=parts
    return f'{y:04}-{m:02}'
def ev(text):return dict(page=1,text=text)
def get(p,s):return re.search(p,s,re.M)
def rec():return dict.fromkeys('site_name customer_number contract_number billing_date usage_start_date usage_end_date target_month usage_amount usage_unit billed_amount'.split()) | dict(line_items=[],evidence={})
def put(r,k,v,q):
    r[k]=v;r['evidence'][k]=ev(q)
def parse(f):
    stem=f.stem
    raw=scans.get(stem) or Path('scratch',stem+'.txt').read_text()
    rows=[' '.join(x.split()) for x in raw.splitlines() if x.strip()]
    s='\n'.join(rows)
    if stem in scans: issuer=rows[0]
    elif '上下水道料金 請求書' in rows[0]: issuer=rows[0].split()[0]
    else: issuer=next(l for l in rows if '〒' in l).split()[-1]
    kind='electricity' if 'kWh' in s else 'water' if 'm³' in s else 'waste'
    doc=dict(file_name=f.name,document_type=kind,issuer=issuer,status='success',review_reasons=[],records=[],totals=[],evidence={'issuer':ev(issuer)})
    def common(r):
        m=get(r'(?:ご?請求日|発行日)[：\s]+('+D+')',s);put(r,'billing_date',iso(m[1]),m[0])
        m=get(r'(?:ご?使用期間|作業期間|収集期間) ('+D+r')(?:\s*[～-]\s*| から )('+D+r')(?: まで)?',s)
        for k,j in [('usage_start_date',1),('usage_end_date',2)]:put(r,k,iso(m[j]),m[0])
        m=get(r'(?:対象年月|対象月|対象) ('+M+')',s)
        if m:put(r,'target_month',iso(m[1]),m[0])
    if '総括' in rows[0]:
        header=next(x for x in rows if x.startswith('No.'))
        for row in rows:
            if get(r'^\d+ ',row):
                tokens=row.split();r=rec();common(r)
                for k,v in zip(['site_name','customer_number','contract_number','usage_amount','usage_unit','billed_amount'],[tokens[1],tokens[2],tokens[3],num(tokens[-2]),'kWh',num(tokens[-1])]):
                    put(r,k,v,header+'\n'+row)
                doc['records'].append(r)
            if row.startswith('合計 '):
                _,u,b=row.split()
                doc['totals'].append(dict(label='合計',usage_amount=num(u),usage_unit='kWh',amount=num(b),evidence=ev(header+'\n'+row)))
        return doc
    r=rec();common(r)
    for k,pattern in [('site_name',r'(?:ご使用場所|施設名|排出事業場|排出場所) ([^\s]+)'),('customer_number',r'(?:お客様番号|顧客コード) ([A-Z\d-]+)'),('contract_number',r'契約番号 ([A-Z\d-]+)')]:
        m=get(pattern,s)
        if m and m[1]!='請求月':put(r,k,m[1],m[0])
    if 'お客さま番号 水栓番号' in s:
        m=get(r'お客さま番号 水栓番号\n(\S+)',s)
        put(r,'customer_number',m[1],'お客さま番号\n'+m[1])
        m=get(r'ご使用場所 請求月\n(\S+) ('+M+')',s)
        put(r,'site_name',m[1],'ご使用場所\n'+m[1])
        put(r,'target_month',iso(m[2]),'請求月\n'+m[2])
    m=get(r'(ご使用量|使用水量) ((?:今回)?ご請求金額(?:（税込）)?)\n('+N+r' (?:kWh|m³)) ('+N+' 円)',s)
    if m:
        ul,bl,u,b=m.groups();a,unit=u.split()
        put(r,'billed_amount',num(b.split()[0]),bl+'\n'+b)
        uq=ul+'\n'+u
    else:
        m=get(r'(?:使用水量|収集量合計|総重量) ('+N+r') (m³|kg)',s)
        a,unit=m.groups();uq=m[0]
        m=get(r'(?:ご請求金額（税込）|請求金額合計|ご請求額\(税込\)) ¥?('+N+r')(?: 円)?',s)
        put(r,'billed_amount',num(m[1]),m[0])
    put(r,'usage_amount',num(a),uq);put(r,'usage_unit',{'m³':'m3'}.get(unit,unit),uq)
    for row in rows:
        if kind=='waste':
            m=get(r'^(?:\d+/\d+ )?(.+?) ('+N+') (kg|回) \S+ ('+N+')$',row)
            if m:
                desc,qty,unit,b=m.groups()
                r['line_items'].append(dict(description=desc,amount=num(b),quantity=num(qty),quantity_unit=unit,evidence=ev(row)))
                continue
        m=get(r'^((?:水道料金|下水道使用料) \S+|基本料金|電力量料金(?:（第\d段階）)?|燃料費調整額|再エネ発電賦課金|消費税等?（10%）|前月分調整額（検針誤りによる精算）) (.*?)?('+N+')$',row)
        if m:
            desc,calc,b=m.groups(); item=dict(description=desc,amount=num(b),evidence=ev(row))
            q=get('('+N+r')(kWh|m³|kVA|kW)',calc)
            if q:item.update(quantity=num(q[1]),quantity_unit={'m³':'m3'}.get(q[2],q[2]))
            r['line_items'].append(item)
    doc['records'].append(r)
    return doc
files=sorted(Path('input').glob('*.pdf'))
docs=[parse(f) for f in files]
index={d['file_name'][:-4]:d for d in docs}
def review(stem,i,k,detail):
    d=index[stem];d['status']='needs_review'
    d['review_reasons'].append(dict(code='inconsistent_values',field=k,record_index=i,detail=detail))
for stem,i in [('af1745553b',1),('2dbde10e28',0)]:
    review(stem,i,'billed_amount','あさひ西センター（MS-0090115）の同一期間・同一使用量2,406 kWhについて、総括表 af1745553b.pdf（1頁）は83,283円、個別明細 2dbde10e28.pdf（1頁）は85,263円。差額1,980円の説明はない。')
for stem in ['96febcef4a','47284789bc']:
    for k,detail in [('usage_amount','58 m³に対し85 m³'),('billed_amount','17,232円に対し27,465円')]:
        review(stem,0,k,f'あさひ中央第二店の同一顧客・対象月・利用期間・請求日について、47284789bc.pdf（1頁）と96febcef4a.pdf（1頁）で{detail}。両票に訂正・優先順位の記載がなく、有効な値は未確定。')
for stem in ['d7a378fc05','dc2b20e0ef']:
    review(stem,0,'usage_amount','同一水栓 AS-25-1185 の連続する期間で、10月分 d7a378fc05.pdf（1頁）の「今回指針 22,810」と11月分 dc2b20e0ef.pdf（1頁）の「前回指針 22,801」が一致しない。各月の使用水量は印字値を保持。')
for d in docs:
    for i,r in enumerate(d['records']):
        its=r['line_items']
        if its and sum(it['amount'] for it in its)!=r['billed_amount']:
            review(d['file_name'][:-4],i,'billed_amount',f"明細の合計{sum(it['amount'] for it in its):,}円と、印字された請求金額{r['billed_amount']:,}円が一致しない。")
        assert all(r[k] is not None for k in r if k!='contract_number'), (d['file_name'],r)
    for t in d['totals']:
        assert sum(r['billed_amount'] for r in d['records'])==t['amount']
        assert sum(r['usage_amount'] for r in d['records'])==t['usage_amount']
result={'schema_version':'1.0','documents':docs}
schema=json.loads(Path('spec/invoice_extraction.schema.json').read_text())
Draft202012Validator(schema).validate(result)
Path('output/results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
for d in docs:
    print(d['file_name'], d['issuer'], d['status'], [(r['site_name'],r['customer_number'],r['contract_number'],r['billing_date'],r['usage_amount'],r['billed_amount'],len(r['line_items'])) for r in d['records']])
