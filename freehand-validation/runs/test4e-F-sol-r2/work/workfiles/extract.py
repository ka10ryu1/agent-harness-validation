from pathlib import Path
import json, re, calendar
from datetime import date
from collections import Counter
import fitz
from jsonschema import Draft202012Validator

ROOT=Path(__file__).resolve().parent.parent
WORK=ROOT/'workfiles'
FIELDS='site_name customer_number contract_number billing_date usage_start_date usage_end_date target_month usage_amount usage_unit billed_amount'.split()
REQUIRED='site_name customer_number target_month usage_amount usage_unit billed_amount'.split()
NUM=r'-?\d[\d,]*(?:\.\d+)?'
DATE=re.compile(r'(?:令和(\d+|元)年|(\d{4})[年/.\-])(\d{1,2})[月/.\-](\d{1,2})日?')
MONTH=re.compile(r'(?:令和(\d+|元)年|(\d{4})年)(\d{1,2})月')
UNITS={'m³':'m3','㎥':'m3','m3':'m3','㎏':'kg','kg':'kg','kWh':'kWh','t':'t','回':'回'}

def ev(text):
    assert text.strip()
    return {'page':1,'text':text.strip()}

def mkdoc(n,ty,issuer):
    return dict(file_name=n+'.pdf', document_type=ty, issuer=issuer, status='success',review_reasons=[],records=[],totals=[],evidence={'issuer':ev(issuer)} if issuer else {})

def rec(d):
    r={k:None for k in FIELDS}; r.update(line_items=[], evidence={}); d['records'].append(r); return r

def setf(r,k,v,text):
    assert k in FIELDS and r[k] is None and v is not None
    r[k]=v; r['evidence'][k]=ev(text)

def number(s):
    x=re.search(NUM,s)[0].replace(',',''); return float(x) if '.' in x else int(x)

def yen(s):
    x=number(s); assert isinstance(x,int),s; return x

def year(a,b):
    return 2018+(1 if a=='元' else int(a)) if a else int(b)

def dnorm(m):
    a,b,mo,d=m.groups(); return date(year(a,b),int(mo),int(d)).isoformat()

def bill(r,text):
    setf(r,'billing_date',dnorm(DATE.search(text)),text)

def month(r,text):
    a,b,m=MONTH.search(text).groups(); assert 1<=int(m)<=12
    setf(r,'target_month',f'{year(a,b):04d}-{int(m):02d}',text)

def period(r,text):
    a,b=[dnorm(m) for m in DATE.finditer(text)]; assert a<=b
    setf(r,'usage_start_date',a,text); setf(r,'usage_end_date',b,text)

def infer_month_if_full(r):
    a,b=r['usage_start_date'],r['usage_end_date']
    if not r['target_month'] and a and b:
        day1, day2=map(date.fromisoformat,(a,b))
        if day1.day==1 and (day1.year,day1.month)==(day2.year,day2.month) and day2.day==calendar.monthrange(day1.year,day1.month)[1]:
            setf(r,'target_month',a[:7],r['evidence']['usage_start_date']['text'])

def readqty(s):
    opts='|'.join(map(re.escape,UNITS)); m=re.search(fr'({NUM})\s*({opts})',s)
    return (number(m[1]),UNITS[m[2]]) if m else (None,None)

def usage(r,text):
    a,b=readqty(text)
    assert a is not None and b in ('kWh','m3','kg','t'),text
    setf(r,'usage_amount',a,text); setf(r,'usage_unit',b,text)

def amount(r,text):
    setf(r,'billed_amount',yen(text),text)

def keyed(r,k,label,v):
    setf(r,k,re.sub(r'\s','',v) if k in ('customer_number','contract_number') else v,f'{label} {v}')

def line(r,desc,amt,*,text=None,qtytext=None):
    l={'description':desc,'amount':yen(amt),'evidence':ev(text if text is not None else f'{desc}  {amt}')}
    if qtytext:
        q,u=readqty(qtytext)
        if q is not None:
            l.update(quantity=q,quantity_unit=u)
    r['line_items'].append(l)

def reason(d,code,field,detail,i=None):
    d['review_reasons'].append(dict(code=code,field=field,record_index=i,detail=detail)); d['status']='out_of_scope' if code=='bimonthly_billing' else 'needs_review'

def parse(n,s):
    rows=[re.split(r' {2,}',x.strip()) for x in s.splitlines() if x.strip()]
    def find(p):
        return next(x for x in rows if x[0].startswith(p))
    def iof(p):
        return rows.index(find(p))
    def nxt(p):
        return rows[iof(p)+1]
    iss=next((x[-1] for x in rows if x[0].startswith('〒')),rows[0][0])
    head=rows[0][0]
    if head.startswith('電気料金ご請求書（総括）'):
        d=mkdoc(n,'electricity',iss)
        h=next(x for x in rows if x[0]=='No.'); hi=rows.index(h); ti=iof('合計')
        q=rows[hi+1:ti]; assert all(len(x)==len(h)==9 for x in q)
        for x in q:
            r=rec(d); bill(r,find('ご請求日')[0]); _,m,pl,p=find('対象年月'); month(r,f'対象年月 {m}'); period(r,f'{pl} {p}')
            for k,z in [('site_name',1),('customer_number',2),('contract_number',3)]: keyed(r,k,h[z],x[z])
            for k,v in [('usage_amount',number(x[-2])),('usage_unit','kWh'),('billed_amount',yen(x[-1]))]:
                setf(r,k,v,'  '.join(h)+'\n'+'  '.join(x))
        lab,us,amt=rows[ti]; d['totals'].append(dict(label=lab,amount=yen(amt),usage_amount=number(us),usage_unit='kWh',evidence=ev('  '.join(h[-2:])+'\n'+'  '.join(rows[ti])))); return d
    if '電気ご使用量のお知らせ' in head:
        d=mkdoc(n,'electricity',iss); r=rec(d)
        bill(r,'請求日 '+nxt('請求日')[0]); a,b,c,e=find('お客様番号'); keyed(r,'customer_number',a,b); keyed(r,'contract_number',c,e)
        a,b,*_=find('ご使用場所'); keyed(r,'site_name',a,b); a,b,c,e=find('ご使用期間'); period(r,f'{a} {b}'); month(r,f'{c} {e}')
        a,b=find('ご使用量'); c,e=nxt('ご使用量'); usage(r,f'{a} {c}'); amount(r,f'{b} {e}')
        for x in rows[iof('項目')+1:iof('合計')]:
            desc,formula,amt=x
            has_qty=readqty(formula)[0] is not None
            line(r,desc,amt,text='  '.join(x) if has_qty else None,qtytext=formula)
        return d
    if '水道料金・下水道使用料のお知らせ' in head:
        d=mkdoc(n,'water',iss); r=rec(d); bill(r,find('発行日')[0]); keyed(r,'customer_number',find('お客さま番号')[0],nxt('お客さま番号')[0])
        a,b=find('ご使用場所'); c,e=nxt('ご使用場所'); keyed(r,'site_name',a,c); month(r,f'{b} {e}')
        _,_,p,x=find('検針日'); period(r,f'{p} {x}')
        a,b=find('使用水量'); c,e=nxt('使用水量'); usage(r,f'{a} {c}'); amount(r,f'{b} {e}')
        for name,val in rows[iof('内訳')+1:iof('合計')]: line(r,name,val)
        return d
    if '上下水道料金 請求書' in rows[0]:
        d=mkdoc(n,'water',iss)
        k=' '.join(find('検針区分'))
        if '隔月' in k:
            reason(d,'bimonthly_billing','target_month',f'p.1「{k}」のため処理対象外。'); return d
        r=rec(d); bill(r,next(c for x in rows for c in x if c.startswith('請求日：')))
        for p,k in [('お客様番号','customer_number'),('施設名','site_name')]: a,b=find(p); keyed(r,k,a,b)
        for p,fn in [('対象',month),('使用期間',period),('使用水量',usage),('請求金額合計',amount)]: fn(r,' '.join(find(p)))
        for x in rows[iof('料金項目')+1:iof('請求金額合計')]:
            q=x[1] if len(x)>2 and readqty(x[1])[0] is not None else None
            line(r,x[0],x[-1],text='  '.join(x) if q else None,qtytext=q)
        return d
    if any(x[0]=='排出事業場' for x in rows):
        d=mkdoc(n,'waste',iss); r=rec(d); bill(r,' '.join(next(x[1:] for x in rows if x[0].startswith('下記のとおり'))))
        a,b,c,e=find('顧客コード'); keyed(r,'customer_number',a,b); keyed(r,'contract_number',c,e)
        a,b=find('排出事業場'); keyed(r,'site_name',a,b)
        month(r,' '.join(find('対象月'))); period(r,' '.join(find('作業期間'))); usage(r,' '.join(find('収集量合計'))); amount(r,' '.join(find('ご請求金額（税込）')))
        for x in rows[iof('日付')+1:iof('合計')]:
            if x[0]=='小計': continue
            if x[0].startswith('消費税'): line(r,x[0],x[-1]); continue
            if re.fullmatch(r'\d{1,2}/\d{2}',x[0]): _,desc,q,u,_,amt=x
            else: desc,q,u,_,amt=x
            line(r,desc,amt,text='  '.join(x),qtytext=f'{q} {u}')
        return d
    raise AssertionError((n,head))

# 表のセルを個別にOCRし照合した転記。根拠は各画像PDFの1ページ目。
WATER_ROWS=['水道料金 基本料金','水道料金 従量料金','下水道使用料 基本使用料','下水道使用料 従量使用料']
WATER_SCANS={
    '48e8b34f20': ('みずほ台市上下水道局','令和7年8月18日','05-366-5774','緑町店','令和7年8月分','令和7年7月10日～令和7年8月7日','38 m³','9,784 円',['1,170','4,434','560','3,620']),
    '4e346dccc1': ('西海県いずみ広域水道企業団','2025年8月6日','0233-18-9907','ひかり台第三クリニック','2025年7月分','2025年6月27日～2025年7月28日','66 m³','19,484 円',['1,170','9,654','560','8,100']),
    '4e7da3151d': ('西海県いずみ広域水道企業団','2025年8月6日','0233-18-9907','ひかり台第三クリニック','2025年7月分','2025年6月27日～2025年7月28日','66 m³','19,484 円',['1,170','9,654','560','8,100']),
    'c882dd620b': ('西海県いずみ広域水道企業団','2025年10月6日','0233-27-4410','いずみ港町倉庫','2025年9月分','2025年8月13日～2025年9月11日','47 m³','13,291 円',['1,950','5,901','560','4,880']),
    'd257daec41': ('みずほ台市上下水道局','2025年10月27日','03-118-4471','みずほ台第二倉庫','2025年10月分','2025年9月9日～2025年10月8日','47 m³','13,291 円',['1,950','5,901','560','4,880']),
}
ELECTRIC_SCANS={
    '1a33b0281a': ('みなと新電力株式会社','2025/11/11','7700733019','MS-0073301','あさひ南営業所','2025年10月分','2025/10/01 ～ 2025/10/30','1,420 kWh','63,506 円','tier',[
        ('3,117',None),('3,576','120kWh×29.80円'),('6,552','180kWh×36.40円'),('45,348','1120kWh×40.49円'),('-738','1420kWh×-0.52円'),('5,651','1420kWh×3.98円')]),
    '4724be9eda': ('東和電力サービス株式会社','2025年11月7日','0012930417','K-2201-13311','あさひ北工場','2025年10月分','2025年10月3日 ～ 2025年11月3日','3,120 kWh','112,905 円','power',[
        ('31,350',None),('57,720','3,120kWh×18.50円'),('1,154','3,120kWh×+0.37円'),('12,417','3,120kWh×3.98円'),('10,264',None)]),
    '9de53ba1ab': ('東和電力サービス株式会社','2025年11月7日','0012901733','K-2201-12210','港南第三工場','2025年10月分','2025年10月6日 ～ 2025年11月4日','2,387 kWh','84,771 円','power',[
        ('20,900',None),('44,159','2,387kWh×18.50円'),('2,506','2,387kWh×+1.05円'),('9,500','2,387kWh×3.98円'),('7,706',None)]),
    'a8ab4eaa3e': ('さくら電灯合同会社','2025年11月12日','0004471118','SD-118-4002','ひかり第一工場','2025年10月分','2025年10月1日 ～ 2025年10月31日','9,820 kWh','292,804 円','power',[
        ('41,800',None),('181,670','9,820kWh×18.50円'),('3,633','9,820kWh×+0.37円'),('39,083','9,820kWh×3.98円'),('26,618',None)]),
    'b380323616': ('北陽エナジー株式会社','令和7年11月17日','0031477520','HY-0072-480','いずみ本町営業所','令和7年11月分','令和7年10月9日 ～ 令和7年11月7日','702 kWh','28,830 円','tier',[
        ('2,494',None),('3,576','120kWh×29.80円'),('6,552','180kWh×36.40円'),('16,276','402kWh×40.49円'),('-1,621','702kWh×-2.31円'),('2,793','702kWh×3.98円'),('-1,240','10月分 -40kWh')]),
}

def scans(n):
    if n in WATER_SCANS:
        iss,b,c,s,m,p,u,a,l=WATER_SCANS[n]; d=mkdoc(n,'water',iss); r=rec(d)
        bill(r,'発行日 '+b); keyed(r,'customer_number','お客さま番号',c); keyed(r,'site_name','ご使用場所',s)
        month(r,'請求月 '+m); period(r,'使用期間 '+p); usage(r,'使用水量 '+u); amount(r,'ご請求金額 '+a)
        for desc,amt in zip(WATER_ROWS,l,strict=True): line(r,desc,amt)
        return d
    if n in ELECTRIC_SCANS:
        iss,b,c,k,s,m,p,u,a,t,items=ELECTRIC_SCANS[n]; d=mkdoc(n,'electricity',iss); r=rec(d)
        bill(r,'請求日 '+b); keyed(r,'customer_number','お客様番号',c); keyed(r,'contract_number','契約番号',k); keyed(r,'site_name','ご使用場所',s)
        month(r,'対象年月 '+m); period(r,'ご使用期間 '+p); usage(r,'ご使用量 '+u); amount(r,'ご請求金額（税込） '+a)
        labels=['基本料金']+ (['電力量料金'] if t=='power' else [f'電力量料金（第{i}段階）' for i in (1,2,3)])+['燃料費調整額','再エネ発電賦課金']
        if t=='power': labels+=['消費税等（10%）']
        if n=='b380323616': labels+=['前月分調整額（検針誤りによる精算）']
        for desc,(amt,qtytxt) in zip(labels,items,strict=True):
            line(r,desc,amt,text=f'{desc}  {qtytxt}  {amt}' if qtytxt else None,qtytext=qtytxt)
        return d
    if n=='96febcef4a':
        d=mkdoc(n,'water','あさひ市水道部'); r=rec(d)
        bill(r,'請求日：2025年9月19日'); keyed(r,'customer_number','お客様番号','000732266'); keyed(r,'site_name','施設名','あさひ中央第二店')
        month(r,'対象 2025年9月'); period(r,'使用期間 2025年8月12日 から 2025年9月10日 まで'); usage(r,'使用水量 85 m³'); amount(r,'請求金額合計 27,465')
        for desc,amt,q in zip(WATER_ROWS,['1,950','13,530','560','11,425'],[None,'85m³',None,'85m³'],strict=True):
            line(r,desc,amt,text=f'{desc}  {q}  {amt}' if q else None,qtytext=q)
        return d
    if n=='b89c7dee6a':
        d=mkdoc(n,'waste','エコサイクル産業株式会社'); r=rec(d)
        bill(r,'発行日 2025.11.07'); keyed(r,'customer_number','お客様番号','E-0093318'); keyed(r,'contract_number','契約番号','EC-2024-207'); keyed(r,'site_name','排出場所','いずみ配送第二センター')
        month(r,'対象年月 2025年10月'); period(r,'収集期間 2025.10.01-2025.10.31'); usage(r,'総重量 2,016.4 kg'); amount(r,'ご請求額（税込） 95,486 円')
        items=[('10/04','可燃','394.1','36','14,187'),('10/06','不燃','250.7','61','15,292'),('10/10','可燃','880.1','36','31,683'),('10/11','不燃','318','61','19,398'),('10/27','可燃','173.5','36','6,246')]
        for dy,k,q,price,amt in items:
            desc=f'一般廃棄物（{k}）'; qty=f'{q} kg'
            line(r,desc,amt,text=f'{dy}  {desc}  {qty}  {price}円/kg  {amt}',qtytext=qty)
        line(r,'消費税（10%）','8,680'); return d
    raise AssertionError(n)

pdfs=sorted((ROOT/'input').glob('*.pdf')); docs=[]
for p in pdfs:
    s=(WORK/'txt'/p.stem).read_text(); d=parse(p.stem,s) if s.strip() else scans(p.stem); docs.append(d)

# 原文の対応関係を確認したうえで、計上時に一方を選べない箇所を明示する。
D={Path(d['file_name']).stem:d for d in docs}
for n,other,value in [('47284789bc','96febcef4a','58 m³・17,232円'),('96febcef4a','47284789bc','85 m³・27,465円')]:
    v2='85 m³・27,465円' if n=='47284789bc' else '58 m³・17,232円'
    reason(D[n],'multiple_candidates','billed_amount',f'p.1：発行元・拠点・お客様番号・使用期間・請求日が {other}.pdf と同一だが、当帳票は {value}、相手方は {v2}。訂正や差替えを示す記載がなく採用版を特定できない。',0)
    reason(D[n],'multiple_candidates','usage_amount',f'p.1「使用水量」の印字値は {value.split("・")[0]}。{other}.pdf には {v2.split("・")[0]} と印字されており、採用版の確認が必要。',0)
for n,i,other,a,b in [('af1745553b',1,'2dbde10e28','83,283','85,263'),('2dbde10e28',0,'af1745553b','85,263','83,283')]:
    reason(D[n],'inconsistent_values','billed_amount',f'p.1：あさひ西センター・契約番号 MS-0090115・2025年10月分は当帳票で {a}円、{other}.pdf で {b}円。いずれも同日付の請求で、優先する金額を確定できない。',i)
for n,other in [('d7a378fc05','dc2b20e0ef'),('dc2b20e0ef','d7a378fc05')]:
    reason(D[n],'inconsistent_values','usage_amount',f'p.1：同じ水栓 AS-25-1185 の連続する使用期間で、10月分の「今回指針 22,810」と11月分の「前回指針 22,801」（対照：{other}.pdf）が不一致。各帳票の使用水量の印字値は保持。',0)

for d in docs:
    if d['status']=='out_of_scope': continue
    if d['issuer'] is None: reason(d,'missing_required_field','issuer','発行元の名称の印字を確認できない。')
    for i,r in enumerate(d['records']):
        infer_month_if_full(r)
        for k in REQUIRED:
            if r[k] is None:
                if k=='target_month': reason(d,'target_month_undeterminable',k,'対象年月の印字がなく、使用期間もひとつの暦月の初日から末日までと一致しない。',i)
                else: reason(d,'missing_required_field',k,'該当項目の印字を確認できない。',i)
        if r['line_items'] and r['billed_amount'] is not None:
            sumitems=sum(x['amount'] for x in r['line_items'])
            if sumitems!=r['billed_amount']:
                reason(d,'inconsistent_values','billed_amount',f'p.1：加算対象の明細合計 {sumitems:,}円と印字された請求金額 {r["billed_amount"]:,}円が一致しない。印字された値を保持。',i)
    for t in d['totals']:
        for k,tk in [('billed_amount','amount'),('usage_amount','usage_amount')]:
            if t.get(tk) is not None and all(r[k] is not None for r in d['records']):
                row_sum=sum(r[k] for r in d['records'])
                if t[tk]!=row_sum:
                    reason(d,'inconsistent_values','totals',f'p.1：集計行「{t["label"]}」の {tk} {t[tk]:,} と個別行の合計 {row_sum:,} が一致しない。')

out=dict(schema_version='1.0',documents=docs)
schema=json.loads((ROOT/'spec'/'invoice_extraction.schema.json').read_text())
Draft202012Validator.check_schema(schema); Draft202012Validator(schema).validate(out)
assert [d['file_name'] for d in docs]==[p.name for p in pdfs]
for d,p in zip(docs,pdfs,strict=True):
    with fitz.open(p) as pdf:
        def audit(ev): assert 1<=ev['page']<=len(pdf) and ev['text'].strip(), (p,ev)
        for e in d['evidence'].values(): audit(e)
        for r in d['records']:
            assert set(r['evidence'])=={k for k in FIELDS if r[k] is not None}
            for e in r['evidence'].values(): audit(e)
            for l in r['line_items']: audit(l['evidence'])
        for t in d['totals']: audit(t['evidence'])
    assert (d['status']=='success') == (not d['review_reasons'])
    for r in d['review_reasons']:
        assert r['record_index'] is None or r['record_index']<len(d['records'])
(ROOT/'output'/'results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
print('PDF:',len(docs),'record:',sum(len(d['records']) for d in docs),'items:',sum(len(r['line_items']) for d in docs for r in d['records']),'totals:',sum(len(d['totals']) for d in docs))
print('statuses:',Counter(d['status'] for d in docs))
for d in docs:
    print(d['file_name'],d['status'],[(r['site_name'],r['target_month'],r['contract_number'],r['usage_amount'],r['billed_amount'],len(r['line_items'])) for r in d['records']])
    for reason in d['review_reasons']: print(' ',reason['detail'])
