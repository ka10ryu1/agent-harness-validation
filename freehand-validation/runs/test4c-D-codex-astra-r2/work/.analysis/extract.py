from pathlib import Path
from collections import defaultdict, Counter
from datetime import date
import re, json, fitz, jsonschema

root=Path('/work')
fields='site_name customer_number contract_number billing_date usage_start_date usage_end_date target_month usage_amount usage_unit billed_amount'.split()
def evidence(text): return dict(page=1,text=text)
def num(text):
    n=text.replace(',','')
    return float(n) if '.' in n else int(n)
def fmtdate(raw):
    parts=[int(s) for s in re.findall(r'\d+',raw)]
    if '令和' in raw: parts[0]+=2018
    if len(parts)==2: return date(*parts,1).isoformat()[:7]
    return date(*parts).isoformat()
def record():
    return {**dict.fromkeys(fields),'line_items':[],'evidence':{}}
def put(r,key,value,source):
    r[key]=value
    r['evidence'][key]=evidence(source)
def item(r,desc,amount,source,qty=None,unit=None):
    line=dict(description=desc,amount=num(amount),evidence=evidence(source))
    if qty is not None: line.update(quantity=num(qty),quantity_unit=unit)
    r['line_items'].append(line)
def period(r,label,value):
    dates=re.findall(r'(?:令和)?\d+年\d+月\d+日|\d{4}[/\.]\d{2}[/\.]\d{2}',value)
    assert len(dates)==2,value
    for k,v in zip(['usage_start_date','usage_end_date'],dates): put(r,k,fmtdate(v),label+' '+value)
def scan_water(site,cust,bill,month,span,qty,amount,lines):
    s=f'発行日 {bill}|お客さま番号|{cust}|ご使用場所|{site}|請求月|{month}|使用期間|{span}|使用水量|{qty} m³|ご請求金額|{amount} 円|金額（円）'
    for label,fee in zip(['水道料金 基本料金','水道料金 従量料金','下水道使用料 基本使用料','下水道使用料 従量使用料'],lines):
        s+=f'|{label}|{fee}'
    return s+'|合計|'+amount
def scan_elec(site,cust,contract,bill,month,span,qty,amount,lines):
    return f'請求日|{bill}|お客様番号|{cust}|契約番号|{contract}|ご使用場所|{site}|対象年月|{month}|ご使用期間|{span}|ご使用量|{qty} kWh|ご請求金額（税込）|{amount} 円|金額（円）|'+lines+'|合計|'+amount
clinic=scan_water('ひかり台第三クリニック','0233-18-9907','2025年8月6日','2025年7月分','2025年6月27日～2025年7月28日','66','19,484',['1,170','9,654','560','8,100'])
scans={
 '48e8b34f20':('water','みずほ台市上下水道局',scan_water('緑町店','05-366-5774','令和7年8月18日','令和7年8月分','令和7年7月10日～令和7年8月7日','38','9,784',['1,170','4,434','560','3,620'])),
 '4e346dccc1':('water','西海県いずみ広域水道企業団',clinic),
 '4e7da3151d':('water','西海県いずみ広域水道企業団',clinic),
 'd257daec41':('water','みずほ台市上下水道局',scan_water('みずほ台第二倉庫','03-118-4471','2025年10月27日','2025年10月分','2025年9月9日～2025年10月8日','47','13,291',['1,950','5,901','560','4,880'])),
 '96febcef4a':('water','あさひ市水道部','請求日：2025年9月19日|お客様番号|000732266|施設名|あさひ中央第二店|対象|2025年9月|使用期間|2025年8月12日 から 2025年9月10日 まで|使用水量|85 m³|金額（円）|水道料金 基本料金|口径25mm|1,950|水道料金 従量料金|85m³|13,530|下水道使用料 基本使用料|560|下水道使用料 従量使用料|85m³|11,425|請求金額合計|27,465'),
 '9de53ba1ab':('electricity','東和電力サービス株式会社',scan_elec('港南第三工場','0012901733','K-2201-12210','2025年11月7日','2025年10月分','2025年10月6日 ～ 2025年11月4日','2,387','84,771','基本料金|20kW×1,100.00円×(185-90)/100|20,900|電力量料金|2,387kWh×18.50円|44,159|燃料費調整額|2,387kWh×+1.05円|2,506|再エネ発電賦課金|2,387kWh×3.98円|9,500|消費税等（10%）|10%|7,706')),
 'a8ab4eaa3e':('electricity','さくら電灯合同会社',scan_elec('ひかり第一工場','0004471118','SD-118-4002','2025年11月12日','2025年10月分','2025年10月1日 ～ 2025年10月31日','9,820','292,804','基本料金|40kW×1,100.00円×(185-90)/100|41,800|電力量料金|9,820kWh×18.50円|181,670|燃料費調整額|9,820kWh×+0.37円|3,633|再エネ発電賦課金|9,820kWh×3.98円|39,083|消費税等（10%）|10%|26,618')),
 'b380323616':('electricity','北陽エナジー株式会社',scan_elec('いずみ本町営業所','0031477520','HY-0072-480','令和7年11月17日','令和7年11月分','令和7年10月9日 ～ 令和7年11月7日','702','28,830','基本料金|8kVA|2,494|電力量料金（第1段階）|120kWh×29.80円|3,576|電力量料金（第2段階）|180kWh×36.40円|6,552|電力量料金（第3段階）|402kWh×40.49円|16,276|燃料費調整額|702kWh×-2.31円|-1,621|再エネ発電賦課金|702kWh×3.98円|2,793|前月分調整額（検針誤りによる精算）|10月分 −40kWh|-1,240')),
 'b89c7dee6a':('waste','エコサイクル産業株式会社','発行日|2025.11.07|お客様番号|E-0093318|契約番号|EC-2024-207|対象年月|2025年10月|排出場所|いずみ配送第二センター|収集期間|2025.10.01-2025.10.31|総重量|2,016.4 kg|ご請求額(税込)|95,486 円|金額(円)|10/04|一般廃棄物（可燃）|394.1|kg|36円/kg|14,187|10/06|一般廃棄物（不燃）|250.7|kg|61円/kg|15,292|10/10|一般廃棄物（可燃）|880.1|kg|36円/kg|31,683|10/11|一般廃棄物（不燃）|318|kg|61円/kg|19,398|10/27|一般廃棄物（可燃）|173.5|kg|36円/kg|6,246|消費税（10%）|10%|8,680'),
}
def table(c,r,kind):
    if kind=='waste':
        for i,v in enumerate(c):
            if re.fullmatch(r'\d+/\d+',v):
                day,desc,q,u,rate,a=c[i:i+6]
                item(r,desc,a,' '.join(c[i:i+6]),q,u)
            elif v.startswith('車両費'):
                desc,q,u,rate,a=c[i:i+5]
                item(r,desc,a,' '.join(c[i:i+5]),q,u)
            elif v.startswith('消費税'):
                item(r,v,c[i+2],' '.join(c[i:i+3]))
    else:
        i=c.index('金額（円）')+1
        while c[i] not in ('合計','請求金額合計'):
            j=i+1
            while not re.fullmatch(r'-?[\d,]+',c[j]): j+=1
            qty=re.search(r'([−\-]?[\d,]+)\s*(kWh|kVA|kW|m³)',c[i+1]) if j>i+1 else None
            args=[qty[1].replace('−','-'),qty[2]] if qty else []
            item(r,c[i],c[j],' '.join(c[i:j+1]),*args)
            i=j+1

def standard(c,kind):
    r=record()
    def lookup(*labels):
        for label in labels:
            for i,s in enumerate(c):
                if s==label: return label,c[i+1],label+' '+c[i+1]
                if re.match('^'+re.escape(label)+r'[：\s]',s): return label,s[len(label):].lstrip('： 　'),s
        return None
    for k,labels in [('site_name',['ご使用場所','施設名','排出事業場','排出場所']),('customer_number',['お客様番号','お客さま番号','顧客コード']),('contract_number',['契約番号']),('billing_date',['請求日','発行日']),('target_month',['対象年月','対象月','請求月','対象'])]:
        a=lookup(*labels)
        if a:
            value=fmtdate(a[1]) if k in ('billing_date','target_month') else a[1]
            put(r,k,value,a[2])
    label,val,_=lookup('ご使用期間','使用期間','作業期間','収集期間')
    period(r,label,val)
    _,val,source=lookup('ご使用量','使用水量','総重量','収集量合計')
    q,u=val.split()
    put(r,'usage_amount',num(q),source)
    put(r,'usage_unit',{'m³':'m3'}.get(u,u),source)
    _,val,source=lookup('今回ご請求金額（税込）','ご請求金額（税込）','ご請求金額','ご請求額(税込)','請求金額合計')
    put(r,'billed_amount',num(re.search(r'[\d,]+',val)[0]),source)
    table(c,r,kind)
    assert r['line_items'] and sum(l['amount'] for l in r['line_items'])==r['billed_amount'],r
    return r

docs={}
summaries=set()
for f in sorted((root/'input').glob('*.pdf')):
    with fitz.open(f) as pdf:
        assert len(pdf)==1
        c=[s.strip() for s in pdf[0].get_text().splitlines() if s.strip()]
    summary='電気料金ご請求書（総括）' in c
    if c:
        kind=('electricity' if '電気' in c[0] else 'water' if '水道' in c[0] else 'waste')
        issuer=c[0] if c[2]=='上下水道料金 請求書' else c[4]
    else:
        kind,issuer,s=scans[f.stem]
        c=s.split('|')
    d=dict(file_name=f.name,document_type=kind,issuer=issuer,status='success',review_reasons=[],records=[],totals=[],evidence={'issuer':evidence(issuer)})
    docs[f.stem]=d
    if summary:
        summaries.add(f.stem)
        start=c.index('No.'); i=start+9
        while c[i]!='合計':
            n,site,cust,contract,point,kind_label,capacity,usage,fee=c[i:i+9]
            r=record()
            for k,v,h in [('site_name',site,1),('customer_number',cust,2),('contract_number',contract,3),('usage_amount',num(usage),7),('usage_unit','kWh',7),('billed_amount',num(fee),8)]:
                put(r,k,v,c[start+h]+' '+c[i+h])
            for k,prefix in [('billing_date','ご請求日'),('target_month','対象年月')]:
                source=next(s for s in c if s.startswith(prefix))
                put(r,k,fmtdate(source),source)
            source=next(s for s in c if s.startswith('ご使用期間'))
            period(r,'ご使用期間',source.split()[1])
            d['records'].append(r)
            i+=9
        d['totals'].append(dict(label=c[i],usage_amount=num(c[i+1]),usage_unit='kWh',amount=num(c[i+2]),evidence=evidence(' '.join(c[start+7:start+9])+'\n'+' '.join(c[i:i+3]))))
        assert sum(r['usage_amount'] for r in d['records'])==num(c[i+1])
        assert sum(r['billed_amount'] for r in d['records'])==num(c[i+2])
    else:
        d['records']=[standard(c,kind)]

def flag(f,status,code,detail,related,field=None,index=None):
    d=docs[f]
    d['status']=status
    reason=dict(code=code,detail=detail,related_files=[docs[x]['file_name'] for x in related])
    if field: reason['field']=field
    if index is not None: reason['record_index']=index
    d['review_reasons'].append(reason)
    if status=='out_of_scope': d['records']=[]

def key(d,r): return (d['issuer'],r['customer_number'],r['site_name'],r['contract_number'],r['target_month'])
def quantities(r): return r['usage_amount'],r['usage_unit'],r['billed_amount']
singles=defaultdict(list)
for f,d in docs.items():
    if f not in summaries: singles[key(d,d['records'][0])].append(f)
for group in singles.values():
    if len(group)==1: continue
    assert len(group)==2
    for old,new,reason in [
        ('ee5a28e67a','6f26f6fc7e','訂正版の1ページに「本書は 2025年9月3日付でお送りした請求書を訂正するものです」とあり、汐見町事務所の8月分を置き換えている。'),
        ('f4e4f1c537','d257daec41','訂正版の1ページに「2025年10月16日発行のお知らせを訂正いたします」とあり、みずほ台第二倉庫の10月分を置き換えている。')]:
        if set(group)=={old,new}:
            flag(old,'out_of_scope','superseded',reason,[new])
            break
    else:
        left,right=group
        r1,r2=[docs[f]['records'][0] for f in group]
        if quantities(r1)!=quantities(r2):
            for f,record_here,other,record_there in [(left,r1,right,r2),(right,r2,left,r1)]:
                for field,label,unit in [('usage_amount','使用水量','m³'),('billed_amount','請求金額合計','円')]:
                    if record_here[field]!=record_there[field]:
                        detail=f'あさひ中央第二店の2025年9月分。双方の1ページで{label}が本票の{record_here[field]:,} {unit}、相手票の{record_there[field]:,} {unit}と異なる。訂正表示はない。'
                        flag(f,'needs_review','conflicting_documents',detail,[other],field,0)
        else:
            for old,new,why in [
                ('48ebc415b3','c6e13ffef3','本票1ページに「【再発行】」および「内容は 2025年11月7日発行分と同一です」と記載。'),
                ('9de53ba1ab','d0f51cbab1','本票1ページ上端に「2025/11/10 13:52 FROM:0120-000-481」のFAXヘッダがあり、相手票にはない。'),
                ('4e7da3151d','4e346dccc1','両票に控え等の表示がなく、双方とも画像のみ。ファイル名の辞書順で相手票を採用。')]:
                if {old,new}==set(group):
                    flag(old,'out_of_scope','duplicate',f'同一請求で、1ページの使用量 {r1["usage_amount"]:,} {dict(m3="m³").get(r1["usage_unit"],r1["usage_unit"])}、請求金額 {r1["billed_amount"]:,} 円が一致。'+why,[new])
                    break
            else: raise AssertionError(group)

for f in sorted(summaries):
    d=docs[f]; retained=[]; matched=[]
    for r in d['records']:
        others=singles.get(key(d,r),[])
        if not others:
            retained.append(r)
            continue
        assert len(others)==1
        other=others[0]; matched.append(other)
        o=docs[other]['records'][0]
        if quantities(r)!=quantities(o):
            assert r['usage_amount']==o['usage_amount'] and r['billed_amount']!=o['billed_amount']
            detail=f'{r["site_name"]}の{r["target_month"]}分。総括表1ページの請求金額は{r["billed_amount"]:,}円、個別票1ページのご請求金額は{o["billed_amount"]:,}円。使用量はともに{r["usage_amount"]:,} kWh。'
            flag(f,'needs_review','cross_document_inconsistency',detail,[other],'billed_amount')
            flag(other,'needs_review','cross_document_inconsistency',detail,[f],'billed_amount',0)
    d['records']=retained
    if not retained and d['status']=='success':
        flag(f,'out_of_scope','covered_by_other_documents',f'総括表1ページの全{len(matched)}拠点について、同じ使用量・金額を印字した個別請求書がある。',matched)

for f,other in [('d7a378fc05','dc2b20e0ef'),('dc2b20e0ef','d7a378fc05')]:
    flag(f,'needs_review','cross_document_inconsistency','あさひ東第二店の水栓 AS-25-1185。10月票1ページの「今回指針 22,810」と11月票1ページの「前回指針 22,801」が一致しない。',[other],'meter_reading',0)

out=root/'output'
data=dict(schema_version='1.0',documents=list(docs.values()))
schema=json.loads((root/'spec/invoice_extraction.schema.json').read_text())
jsonschema.Draft202012Validator(schema).validate(data)
assert {d['file_name'] for d in docs.values()}=={f.name for f in (root/'input').glob('*.pdf')}
for d in docs.values():
    assert bool(d['review_reasons'])==(d['status']!='success')
    for r in d['records']:
        assert set(r['evidence'])=={k for k in fields if r[k] is not None}
        assert all(r[k] is not None for k in fields if k!='contract_number')
    for reason in d['review_reasons']:
        assert all(f!=d['file_name'] and (root/'input'/f).is_file() for f in reason['related_files'])
        assert reason.get('record_index',-1)<len(d['records'])
(out/'results.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
print(Counter(d['status'] for d in docs.values()),Counter(d['document_type'] for d in docs.values()))
print(sum(len(d['records']) for d in docs.values()),sum(len(r['line_items']) for d in docs.values() for r in d['records']))
