from pathlib import Path
import calendar
import json
import re
from datetime import date
from collections import Counter
from decimal import Decimal

import fitz
from jsonschema import Draft202012Validator

tmp = Path('worktmp')
schema = json.loads(Path('spec/invoice_extraction.schema.json').read_text())
docs = {}
fields = schema['$defs']['record']['required'][:-2]
def ev(page, text):
    return {'page': page, 'text': text}

def newdoc(name, kind, issuer):
    assert name not in docs
    doc = dict(file_name=name+'.pdf', document_type=kind, issuer=issuer, status='success', review_reasons=[], records=[], totals=[], evidence={'issuer': ev(1, issuer)})
    docs[name] = doc
    return doc

def record(doc):
    r = dict.fromkeys(fields)
    r.update(line_items=[], evidence={})
    doc['records'].append(r)
    return r

def put(r, key, value, text, page=1):
    r[key] = value
    r['evidence'][key] = ev(page, text)

def reason(doc, code, detail, field=None, index=0):
    doc['status'] = 'out_of_scope' if code == 'bimonthly_billing' else 'needs_review'
    doc['review_reasons'].append(dict(code=code, field=field, record_index=index, detail=detail))

def num(s):
    s = s.replace(',','')
    return float(s) if '.' in s else int(s)

def dates(s):
    return [date(int(y)+(2018 if era else 0),int(m),int(d)).isoformat() for era,y,m,d in re.findall(r'(令和)?(\d+)[年/.](\d+)[月/.](\d+)日?', s)]
def month(s):
    era,y,m = re.search(r'(令和)?(\d+)[年/](\d+)',s).groups()
    return f'{int(y)+(2018 if era else 0):04}-{int(m):02}'

def period(r, s, page):
    start, end = dates(s)
    put(r,'usage_start_date',start,s,page)
    put(r,'usage_end_date',end,s,page)

def usage(r,s,page):
    n,u = re.search(r'([\d,.]+)\s*(kWh|kg|m³)',s).groups()
    put(r,'usage_amount',num(n),s,page)
    put(r,'usage_unit',{'m³':'m3'}.get(u,u),s,page)

def single(r, rows, page=1):
    site, customer, contract, billdate, span, target, used, billed = rows
    for key,s in [('site_name',site),('customer_number',customer),('contract_number',contract)]:
        if s != '-':
            put(r,key,re.split(r'[ ：]',s,maxsplit=1)[1],s,page)
    put(r,'billing_date',dates(billdate)[0],billdate,page)
    period(r,span,page)
    if target == '@period':
        start,end = [date.fromisoformat(r[k]) for k in ['usage_start_date','usage_end_date']]
        assert start.day==1 and start.replace(day=calendar.monthrange(start.year,start.month)[1])==end
        put(r,'target_month',start.isoformat()[:7],span,page)
    elif target != '-':
        put(r,'target_month',month(target),target,page)
    if used != '-':
        usage(r,used,page)
    put(r,'billed_amount',num(re.findall(r'[\d,]+',billed)[-1]),billed,page)

def item(r,row,page):
    descindex = int(bool(re.fullmatch(r'\d+/\d+',row[0])))
    desc = row[descindex]
    obj = dict(description=desc,amount=int(row[-1].replace(',','')),evidence=ev(page,' '.join(row)))
    if descindex or desc.startswith('車両費'):
        obj.update(quantity=num(row[descindex+1]),quantity_unit=row[descindex+2])
    elif len(row)>2:
        match=re.match(r'^([\d,.]+)(kWh|kVA|kW|A|m³)',row[1])
        if match:
            n,u=match.groups()
            obj.update(quantity=num(n), quantity_unit={'m³':'m3'}.get(u,u))
    r['line_items'].append(obj)

def pages(name):
    return [[re.split(r' {2,}',line.strip()) for line in page.splitlines() if line.strip()] for page in (tmp/(name+'.txt')).read_text().split('\f') if page.strip()]

def items(r,rows,page):
    for row in rows:
        if not re.fullmatch(r'-?[0-9,]+',row[-1]):
            continue
        if re.match(r'^(基本料金|電力量料金|燃料費調整額|再エネ発電賦課金|再生可能エネルギー発電促進賦課金|水道料金 |下水道使用料 |車両費|消費税|\d+/\d+$)',row[0]):
            item(r,row,page)

def fetch(rows,label):
    return next(row for row in rows if row[0]==label)

for source in ['singles','scans']:
    for chunk in (tmp/source).read_text().strip().split('#')[1:]:
        name, issuer, *rows = chunk.strip().splitlines()
        kind = 'water' if rows[6].startswith('使用水量') or name=='ca7c82df36' else 'waste' if rows[6].startswith(('収集量','総重量')) else 'electricity'
        doc=newdoc(name,kind,issuer)
        r=record(doc)
        single(r,rows[:8])
        if source=='singles':
            items(r,pages(name)[0],1)
        else:
            for row in rows[8:]:
                item(r,row.split('|'),1)

reason(docs['437549ffe7'],'target_month_undeterminable','1ページの収集期間は「2025年6月21日～2025年7月20日」。対象年月の印字がなく、「7月分」は手書きの追記。','target_month')
reason(docs['c314043c3a'],'target_month_undeterminable','1ページの「対象年月」欄は空欄。ご使用期間「2025/07/15 ～ 2025/08/13」が月をまたぐ。','target_month')
for key,what in [('usage_amount','使用水量'),('usage_unit','使用水量の単位')]:
    reason(docs['ca7c82df36'],'missing_required_field',f'1ページの「使用水量」欄は「―」で、{what}の印字がない。',key)
reason(docs['88f46d43ab'],'handwritten_correction','1ページの使用水量「245 m³」に取り消し線と「254？」の手書きがある。印字値245 m³を採用。','usage_amount')
for name,issuer,text in [('306a4bd690','みずほ台市上下水道局','2025年5月・6月分（2か月分）'),('7d73a57a70','あさひ市水道部','隔月検針（2か月分）')]:
    doc=newdoc(name,'water',issuer)
    reason(doc,'bimonthly_billing',f'1ページに「{text}」と明記。','target_month',None)

def total(doc, row, header, unit, pg):
    doc['totals'].append(dict(label=row[0],usage_amount=num(row[-2]),usage_unit=unit,amount=num(row[-1]),evidence=ev(pg,' '.join(header)+'\n'+' '.join(row))))

for name,kind,issuer in [('08234ec931','waste','グリーンフロー環境サービス株式会社'),('9b499a41ba','electricity','東和電力サービス株式会社')]:
    doc=newdoc(name,kind,issuer)
    rows=pages(name)[0]
    unit='kg' if kind=='waste' else 'kWh'
    header=fetch(rows,'年月')
    common=fetch(rows,'顧客コード' if kind=='waste' else 'お客様番号')
    for row in rows:
        if re.fullmatch(r'\d+年\d+月',row[0]):
            r=record(doc)
            put(r,'site_name',common[3],' '.join(common[2:]))
            put(r,'customer_number',common[1],' '.join(common[:2]))
            if kind=='electricity':
                c=fetch(rows,'契約番号')
                put(r,'contract_number',c[1],' '.join(c[:2]))
            citation=' '.join(header)+'\n'+' '.join(row)
            for k,v in [('target_month',month(row[0])),('usage_amount',num(row[-2])),('usage_unit',unit),('billed_amount',num(row[-1]))]:
                put(r,k,v,citation)
        elif row[0] in ['合計','年間合計','月平均']:
            total(doc,row,header,unit,1)
    assert len(doc['records'])==12

for name,issuer in [('e0a3280579','東和電力サービス株式会社'),('8ed9c136ee','さくら電灯合同会社')]:
    doc=newdoc(name,'electricity',issuer)
    cover,*detail=pages(name)
    c=fetch(cover,'お客様番号')
    b=next(' '.join(row) for row in cover if row[0].startswith('ご請求日'))
    total(doc,next(row for row in cover if row[0] in ['合計','総合計']),fetch(cover,'拠点名'),'kWh',1)
    for pg,rows in enumerate(detail,2):
        for row in rows:
            if row[0].startswith('拠点名：'):
                r=record(doc)
                put(r,'site_name',row[0].split('：')[1],row[0],pg)
                put(r,'contract_number',row[1].split('：')[1],row[1],pg)
                put(r,'customer_number',c[1],' '.join(c[:2]))
                put(r,'target_month',month(c[3]),' '.join(c[2:]))
                put(r,'billing_date',dates(b)[0],b)
            elif row[0]=='ご使用期間':
                period(r,' '.join(row[:2]),pg)
                usage(r,' '.join(row[2:]),pg)
            elif row[0]=='拠点小計（税込）':
                put(r,'billed_amount',num(row[1]),' '.join(row),pg)
            else:
                items(r,[row],pg) if doc['records'] else None
    for r in doc['records']:
        crow=next(row for row in cover if r['contract_number'] in row)
        assert [r['site_name'],r['contract_number'],r['usage_amount'],r['billed_amount']]==[crow[0],crow[1],num(crow[-2]),num(crow[-1])]

name='c55c937828'
doc=newdoc(name,'water','みずほ台市上下水道局')
for pg,rows in enumerate(pages(name),1):
    r=record(doc)
    keys=['ご使用場所','お客さま番号',None,'発行日','使用期間','請求月','使用水量','小計（この水栓）']
    single(r,[' '.join(fetch(rows,k)[:2]) if k else '-' for k in keys],pg)
    items(r,rows,pg)
doc['totals'].append(dict(label='合計請求金額（2栓）',amount=19136,usage_amount=None,usage_unit=None,evidence=ev(2,'合計請求金額（2栓）\n19,136 円')))

name='cc38a8d12e'
doc=newdoc(name,'waste','グリーンフロー環境サービス株式会社')
header='排出拠点 収集量(kg) 税抜金額 消費税 税込金額'
for chunk in (tmp/'sites').read_text().strip().split('\n\n'):
    first,*rest=chunk.splitlines()
    row=first.split('|')
    r=record(doc)
    for k,v,s in [('customer_number','C-002741','お客様番号 C-002741'),('contract_number','WC-2025-0117','契約番号 WC-2025-0117'),('target_month','2025-09','対象年月 2025年9月分'),('billing_date','2025-10-03','請求日 2025/10/03')]:
        put(r,k,v,s)
    period(r,'収集期間 2025/09/01～2025/09/30',1)
    citation=header+'\n'+' '.join(row)
    for k,v in [('site_name',row[0]),('usage_amount',num(row[1])),('usage_unit','kg'),('billed_amount',num(row[-1]))]:
        put(r,k,v,citation)
    for line in rest:
        item(r,line.split('|'),2)
total(doc,['合計','4,752.6','157,531'],header.split(),'kg',1)

assert sorted(docs)==sorted(f.stem for f in Path('input').glob('*.pdf'))
for name,doc in sorted(docs.items()):
    for i,r in enumerate(doc['records']):
        amt=sum(item['amount'] for item in r['line_items'])
        if r['line_items'] and amt!=r['billed_amount']:
            reason(doc,'inconsistent_values',f'レコードの明細合計{amt:,}円と印字された請求金額{r["billed_amount"]:,}円が一致しない。','billed_amount',i)
        assert set(r['evidence'])=={key for key in fields if r[key] is not None}
    for t in doc['totals']:
        for source,dest in [('billed_amount','amount'),('usage_amount','usage_amount')]:
            if t[dest] is None: continue
            s=sum(Decimal(str(r[source])) for r in doc['records'])
            if t['label']=='月平均':
                assert abs(s/len(doc['records'])-Decimal(str(t[dest])))<=1
            else:
                assert s==Decimal(str(t[dest])), (name,t,s)
    print(name,doc['document_type'],doc['status'],len(doc['records']),[len(r['line_items']) for r in doc['records']])
out={'schema_version':'1.0','documents':[docs[key] for key in sorted(docs)]}
Draft202012Validator(schema).validate(out)
Path('output/results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
