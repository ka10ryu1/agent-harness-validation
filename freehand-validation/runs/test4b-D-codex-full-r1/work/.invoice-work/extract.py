from pathlib import Path
import re, json
from datetime import date
from collections import Counter
from decimal import Decimal
import fitz
import jsonschema

work = Path('.invoice-work')
documents = []
titles = {}
fields = 'site_name customer_number contract_number billing_date usage_start_date usage_end_date target_month usage_amount usage_unit billed_amount'.split()

def ev(s,p=1):
    return dict(page=p,text=s)

def doc(key,kind,issuer,title):
    d=dict(file_name=key+'.pdf',document_type=kind,issuer=issuer,status='success',review_reasons=[],records=[],totals=[],evidence={'issuer':ev(issuer)})
    documents.append(d)
    titles[key]=title
    return d

def record(d):
    r=dict.fromkeys(fields)
    r.update(line_items=[],evidence={})
    d['records'].append(r)
    return r

def put(r,key,val,s,p=1):
    r[key]=val
    r['evidence'][key]=ev(s,p)

def num(s):
    s=str(s).replace(',','')
    return float(s) if '.' in s else int(s)

def ident(r,key,s,p):
    if s:
        label,val=s.split('|')
        put(r,key,val,(label+' '+val).strip(),p)

def dates(r,bill,period,month,p=1):
    for key,s in [('billing_date',bill),('usage_start_date',period),('usage_end_date',period),('target_month',month)]:
        if not s: continue
        ds=re.findall(r'(令和)?(\d{4}|\d{1,2})[年./](\d{1,2})(?:[月./](\d{1,2})日?)?',s)
        ix=int(key=='usage_end_date')
        era,year,mon,day=ds[ix]
        y=int(year)+(2018 if era else 0)
        val=f'{y:04}-{int(mon):02}' if key=='target_month' else date(y,int(mon),int(day)).isoformat()
        put(r,key,val,s,p)

def usage(r,s,p=1):
    m=re.search(r'([\d,.]+)\s*(kWh|m³|kg|t)\b',s)
    put(r,'usage_amount',num(m[1]),s,p)
    put(r,'usage_unit',{'m³':'m3'}.get(m[2],m[2]),s,p)

def amount(r,s,p=1):
    put(r,'billed_amount',num(re.findall(r'[\d,]+',s)[-1]),s,p)

def simple(d,site,cust,contract,bill,period,month,use,amt,p=1):
    r=record(d)
    for key,s in zip(fields[:3],[site,cust,contract]): ident(r,key,s,p)
    dates(r,bill,period,month,p)
    if use: usage(r,use,p)
    if amt: amount(r,amt,p)
    return r

def item(r,name,price,source,p=1,q=None,unit=None):
    row=dict(description=name,amount=num(price),evidence=ev(source,p))
    if q is not None: row.update(quantity=num(q),quantity_unit=unit)
    r['line_items'].append(row)

def issue(d,code,field,idx,detail):
    d['status']='out_of_scope' if code=='bimonthly_billing' else 'needs_review'
    d['review_reasons'].append(dict(code=code,field=field,record_index=idx,detail=detail))

def total(d,label,price,source,p=1,q=None,unit=None):
    row=dict(label=label,amount=num(price),evidence=ev(source,p))
    if q is not None: row.update(usage_amount=num(q),usage_unit=unit)
    d['totals'].append(row)

def lines(d,p=1):
    path=work/(d['file_name'][:-4]+f'_{p}.txt')
    return [s.strip() for s in path.read_text().splitlines() if s.strip()]

def waste_rows(d,r,p):
    for line in lines(d,p):
        cols=re.split(r'\s{2,}',line)
        if re.fullmatch(r'\d+/\d+',cols[0]):
            dt,name,q,unit,rate,a=cols
        elif cols[0].startswith('車両費'):
            name,q,unit,rate,a=cols
        elif cols[0].startswith('消費税（'):
            item(r,cols[0],cols[-1],' '.join(cols),p)
            continue
        else: continue
        item(r,name,a,' '.join(cols),p,q,unit)

def wateritems(r,prices,p=1):
    names=['水道料金 基本料金','水道料金 従量料金','下水道使用料 基本使用料','下水道使用料 従量使用料']
    for name,a in zip(names,prices.split(),strict=True): item(r,name,a,f'{name} {a}',p)

def eitem(r,name,calc,a,p):
    m=re.match(r'([\d,.]+)(kWh|kVA|kW|A)',calc)
    item(r,name,a,f'{name} {calc} {a}',p,*(m.groups() if m else (None,None)))

def tier(r,values,p=1,powername='電力量料金'):
    names=['基本料金']+[powername+f'（第{i}段階）' for i in (1,2,3)]+['燃料費調整額','再エネ発電賦課金']
    for name,s in zip(names,values.splitlines(),strict=True): eitem(r,name,*s.split(),p)

def wasteitem(r,p,dt,name,q,unit,rate,a):
    item(r,name,a,' '.join(v for v in (dt,name,q,unit,rate,a) if v),p,q,unit)

def tax(r,a,p):
    item(r,'消費税（10%）',a,'消費税（10%） 10% '+a,p)

d=doc('07f6e86c00','waste','エコサイクル産業株式会社','排出事業場／収集量合計')
r=simple(d,'排出事業場|いずみ食品第二工場','お客様番号|E-0120577','契約番号|EC-2025-077','請求日　2025年10月7日','収集期間 2025年9月1日～2025年9月30日','対象月 2025年9月分',None,'ご請求金額（税込） ¥847,347')
usage(r,'収集量合計 17,391 kg',3)
for p in (1,2,3):waste_rows(d,r,p)

d=doc('4c271772a5','waste','株式会社クリーンリンク環境','排出事業場／収集量合計')
r=simple(d,'排出事業場|あさひ第二倉庫','顧客コード|C-000861','契約番号|WC-2025-0533','請求日　2025/10/24','収集期間 2025/09/16～2025/10/15',None,'収集量合計 1,767.7 kg','ご請求金額（税込） ¥93,619')
waste_rows(d,r,1)
issue(d,'target_month_undeterminable','target_month',0,'1頁「収集期間 2025/09/16～2025/10/15」。対象月の明記がなく、期間が月をまたぐため確定できない。')

d=doc('60411f1dc8','water','みずほ台市上下水道局','水道料金・下水道使用料のお知らせ（請求書）')
r=simple(d,'ご使用場所|みずほ台東倉庫','お客さま番号|03-118-3307',None,'発行日 2025年12月16日','使用期間 2025年11月8日～2025年12月8日','請求月 2025年12月分','使用水量 58 m³','ご請求金額 17,232 円')
wateritems(r,'1,950 8,022 560 6,810')

d=doc('a1991cedb1','water','西海県いずみ広域水道企業団','上下水道料金 請求書')
r=simple(d,'施設名|いずみ南口店','お客様番号|0211-52-0174',None,'請求日：2025年8月12日','使用期間 2025年7月4日 から 2025年8月3日 まで','対象 2025年8月','使用水量 41 m³','請求金額合計 11,473')
for s in lines(d):
    if s.startswith(('水道料金 ','下水道使用料 ')):
        cols=re.split(r'\s{2,}',s)
        q=(41,'m³') if '41m³' in cols else (None,None)
        item(r,cols[0],cols[-1],' '.join(cols),1,*q)

d=doc('aea9278426','water','あさひ市水道部','水道料金・下水道使用料のお知らせ（2か月分）')
issue(d,'bimonthly_billing',None,None,'1頁「隔月検針（2か月分）」。2か月分の一括請求のため業務ルール§8.1の対象外。')

d=doc('b2bd35dca3','electricity','東和電力サービス株式会社','電気ご使用量のお知らせ 兼 ご請求書')
r=simple(d,'ご使用場所|港北営業所','お客様番号|0012560981','契約番号|K-2201-07720','請求日　2025年7月18日','ご使用期間 2025年6月12日 ～ 2025年7月11日','対象年月 2025年7月分','ご使用量 902 kWh','ご請求金額（税込） 42,319 円')
for s in lines(d):
    if s.startswith(('基本料金','電力量料金','燃料費調整額','再エネ発電賦課金')):
        eitem(r,*re.split(r'\s{2,}',s),1)

d=doc('10d8a6cdd0','electricity','東和電力サービス株式会社','電気料金ご請求書（拠点別一覧）')
for s in lines(d):
    if not re.match(r'^\d+\s{2,}',s):continue
    no,site,cust,contract,point,plan,cap,q,a=re.split(r'\s{2,}',s)
    r=simple(d,'|'+site,'|'+cust,'|'+contract,'ご請求日 2025年11月12日','ご使用期間　2025年10月1日～2025年10月31日（全拠点共通）','対象年月　2025年10月分',None,None)
    source=' '.join((no,site,cust,contract))
    for k in fields[:3]:r['evidence'][k]=ev(source)
    s2=' '.join(s.split())
    put(r,'usage_amount',num(q),s2)
    put(r,'usage_unit','kWh','使用量(kWh) 請求金額(円)\n'+q+' '+a)
    put(r,'billed_amount',num(a),s2)
total(d,'合計','2,163,340','使用量(kWh) 請求金額(円)\n合計 66,813 2,163,340',q='66,813',unit='kWh')

d=doc('7ac3389d81','electricity','さくら電灯合同会社','電気料金ご請求書（総括表）')
summary={}
for p in (2,3):
    for line in lines(d,p):
        cols=re.split(r'\s{2,}',line)
        if line.startswith('ご使用場所：'):
            site=cols[0].split('：')[1]
            cust=cols[1].split('：')[1]
            r=record(d)
            dates(r,'ご請求日 令和7年12月10日',None,'対象年月　令和7年11月分')
            put(r,'site_name',site,cols[0],p)
            put(r,'customer_number',cust,cols[1],p)
        elif cols[0]=='契約番号':
            ident(r,'contract_number','契約番号|'+cols[1],p)
            summary[cols[1]]=r
        elif cols[0]=='ご使用期間':
            dates(r,None,' '.join(cols[:2]),None,p)
            usage(r,' '.join(cols[2:]),p)
        elif cols[0].startswith(('基本料金','電力量料金','燃料費調整額','再エネ発電賦課金','消費税等（')):
            eitem(r,*cols,p)
        elif cols[0]=='拠点小計（税込）':
            amount(r,' '.join(cols),p)
ordered=[]
for line in lines(d):
    cols=re.split(r'\s{2,}',line)
    if len(cols)==5 and cols[2] in summary:
        r=summary[cols[2]]
        assert [r[k] for k in ('site_name','customer_number','usage_amount','billed_amount')]==[cols[0],cols[1],num(cols[3]),num(cols[4])]
        ordered.append(r)
assert len(ordered)==len(summary)==4
d['records']=ordered
total(d,'総合計','796,789','使用量(kWh) 請求金額(円)\n総合計 26,783 796,789',q='26,783',unit='kWh')

d=doc('2be502e39a','electricity','北陽エナジー株式会社','電気料金請求書（高圧）')
r=simple(d,'需要場所|いずみ第三工場','顧客番号|00087455','契約番号|HV-31-000917','請求書発行日 令和7年9月10日','使用期間 令和7年8月1日～令和7年8月31日','令和7年8月分の電気料金を下記のとおりご請求申し上げます。','合計使用電力量 74,210 kWh','合計 2,237,304')
for row in '''基本料金 260kW×1,820.00円×(185-98)/100 411,684
電力量料金 74,210kWh×17.46円 1,295,706
燃料費調整額 74,210kWh×+0.42円 31,168
再生可能エネルギー発電促進賦課金 74,210kWh×3.98円 295,355
消費税等相当額 10% 203,391'''.splitlines():
    eitem(r,*row.split(),1)

d=doc('5f4e997b4d','waste','グリーンフロー環境サービス株式会社','排出事業場／収集量合計')
r=simple(d,'排出事業場|ひかり第三センター','顧客コード|G-008813','契約番号|GF-2025-0733','請求日 2025/12/05','収集期間 2025/11/01～2025/11/30','対象月 2025年11月分',None,'ご請求金額（税込） ¥334,964')
usage(r,'収集量合計 8,553.5 kg',2)
types={'P':('廃プラスチック類 処分','48円/kg'),'B':('可燃ごみ 収集運搬','34円/kg'),'C':('段ボール 収集運搬','15円/kg')}
for p,rows in enumerate(['''01 P 365.8 17,558
02 B 255 8,670
05 B 316.1 10,747
06 C 325 4,875
06 B 590.4 20,073
08 C 339.2 5,088
08 P 122 5,856
10 C 57 855
10 B 575.6 19,570
12 B 312 10,608
12 C 332.5 4,987
13 B 347 11,798
13 P 406.1 19,492
14 C 367.6 5,514
14 B 312.4 10,621
15 B 224 7,616
18 P 220.8 10,598''','''18 B 217.1 7,381
19 P 220.8 10,598
19 B 269 9,146
20 P 454 21,792
21 C 148 2,220
22 P 379 18,192
23 B 585 19,890
25 B 473 16,082
27 C 339.1 5,086'''],1):
    for line in rows.splitlines():
        day,t,q,a=line.split()
        desc,rate=types[t]
        wasteitem(r,p,'11/'+day,desc,q,'kg',rate,a)
wasteitem(r,2,'','車両費（4t車）','2','回','9,800円','19,600')
tax(r,'30,451',2)

d=doc('6549b42deb','water','西海県いずみ広域水道企業団','水道料金・下水道使用料のお知らせ（請求書）')
r=simple(d,'ご使用場所|ひかり台第二クリニック','お客さま番号|0233-18-9156',None,'発行日 2025年11月6日','使用期間 2025年9月26日～2025年10月27日','請求月 2025年10月分','使用水量 36 m³','ご請求金額 9,178 円')
wateritems(r,'1,170 4,108 560 3,340')

d=doc('6976866b1a','waste','株式会社クリーンリンク環境','排出拠点／収集量(kg)')
for site,q,net,t,a,rows in [
    ('本社事務所','1,954.2','71,156','7,115','78,271','14 861.9 34,476|16 250.4 3,004|17 841.9 33,676'),
    ('西倉庫','1,151.2','37,586','3,758','41,344','03 200 8,000|12 302.2 3,626|28 649 25,960'),
    ('港南第二工場','1,726','47,015','4,701','51,716','01 663 26,520|16 786.6 9,439|24 276.4 11,056')]:
    r=simple(d,'|'+site,'お客様番号|C-003318','契約番号|WC-2025-0261','請求日 2025/11/05','収集期間 2025/10/01～2025/10/31','対象年月 2025年10月分',None,None)
    row=' '.join((site,q,net,t,a))
    put(r,'usage_amount',num(q),row)
    put(r,'usage_unit','kg','収集量(kg)')
    put(r,'billed_amount',num(a),'拠点計（税込） '+a,2)
    for i,line in enumerate(rows.split('|')):
        day,qty,price=line.split()
        name,rate=('資源ごみ（段ボール）','12円/kg') if i==1 else ('可燃ごみ','40円/kg')
        wasteitem(r,2,'10/'+day,name,qty,'kg',rate,price)
    tax(r,t,2)
total(d,'合計','171,331','排出拠点 収集量(kg) 税抜金額 消費税 税込金額\n合計 4,831.4 171,331',q='4,831.4',unit='kg')

d=doc('7a02cc0356','water','あさひ市水道部','上下水道料金 請求明細（複数栓一括請求）')
for p,(site,cust,q,a,prices) in enumerate([
    ('ひかり駅前店','05-220-1187','31','7,663','1,170 3,293 560 2,640'),
    ('ひかり駅前2号店','05-220-1178','44','12,382','1,950 5,412 560 4,460'),
    ('ひかり駅前店 別館','05-202-1187','18','3,854','1,170 1,244 560 880')],1):
    r=simple(d,'ご使用場所|'+site,'お客さま番号|'+cust,None,'発行日 令和7年9月8日','使用期間 令和7年7月29日～令和7年8月27日','請求月 令和7年8月分','使用水量 '+q+'m³','小計（この水栓） '+a,p)
    wateritems(r,prices,p)
total(d,'合計請求金額（3栓）','23,899','合計請求金額（3栓） 23,899 円',3)

d=doc('9b42ddfd8c','electricity','みなと新電力株式会社','ご請求のお知らせ（電気料金）')
r=simple(d,'ご利用場所|あさひ西営業所',None,'ご契約番号|MS-0071824','ご請求日 2025年11月25日','ご利用期間 2025年10月22日 - 2025年11月20日','2025年11月ご利用分','ご使用量 468 kWh','今月のご請求金額 19,485 円')
tier(r,'''50A 1,558
120kWh×29.80円 3,576
180kWh×36.40円 6,552
168kWh×40.49円 6,802
468kWh×-1.85円 -865
468kWh×3.98円 1,862''')
issue(d,'illegible_value','customer_number',0,'1頁のお客さま番号欄が「経理へ回付」の付箋に覆われ、番号を判読できない。同じ番号の再掲もない。')

d=doc('a3b3452044','water','西海県いずみ広域水道企業団','水道料金・下水道使用料のお知らせ（請求書）')
r=simple(d,'ご使用場所|いずみ北口ビル','お客さま番号|0207-61-3352',None,'発行日 令和7年10月6日','使用期間 令和7年8月27日～令和7年9月25日','請求月 令和7年9月分','使用水量 73 m³','ご請求金額 22,917 円')
wateritems(r,'1,950 11,082 560 9,325')

d=doc('b146ec4861','waste','エコサイクル産業株式会社','廃棄物収集運搬・処分 委託料金明細書')
r=simple(d,'排出場所|いずみ配送第二センター','お客様番号|E-0093318','契約番号|EC-2024-207','発行日 2025.07.07','収集期間 2025.06.01-2025.06.30','対象年月 2025年6月','総重量 2,486.1 kg','ご請求額(税込) 137,270 円')
for day,name,q,rate,a in [('01','可燃','279','36','10,044'),('05','不燃','653.1','61','39,839'),('14','可燃','315.4','36','11,354'),('18','不燃','758.6','61','46,274'),('20','可燃','480','36','17,280')]:
    wasteitem(r,1,'6/'+day,'一般廃棄物（'+name+'）',q,'kg',rate+'円/kg',a)
tax(r,'12,479',1)

d=doc('b8c0d709ce','electricity','東和電力サービス株式会社','電気ご使用量のお知らせ 兼 ご請求書')
r=simple(d,'ご使用場所|みなと第二倉庫','お客様番号|0012773041','契約番号|K-2201-11308','請求日 令和8年1月20日','ご使用期間 令和7年12月12日 ～ 令和8年1月13日','対象年月 令和8年1月分','ご使用量 1,468 kWh','ご請求金額（税込） 64,547 円')
tier(r,'''15kVA 4,676
120kWh×29.80円 3,576
180kWh×36.40円 6,552
1168kWh×40.49円 47,292
1468kWh×-2.31円 -3,391
1468kWh×3.98円 5,842''')

d=doc('ba11a426e5','electricity','北陽エナジー株式会社','電気ご使用量のお知らせ 兼 ご請求書')
r=simple(d,'ご使用場所|いずみ東営業所','お客様番号|0031288417','契約番号|HY-0072-305','請求日 2025年10月17日','ご使用期間 2025年9月9日 ～ 2025年10月8日','対象年月 2025年10月分','ご使用量 733 kWh','合計 34,089')
tier(r,'''10kVA 3,117
120kWh×29.80円 3,576
180kWh×36.40円 6,552
433kWh×40.49円 17,532
733kWh×+0.54円 395
733kWh×3.98円 2,917''')

d=doc('d766143820','waste','株式会社クリーンリンク環境','排出事業場／収集量合計')
r=simple(d,'排出事業場|みなと第五倉庫','顧客コード|C-000744','契約番号|WC-2025-0412','請求日 2025年9月4日','作業期間 2025年8月1日～2025年8月31日','対象月 2025年8月分','収集量合計 3,927.4 kg','合計 192,350')
for i,s in enumerate('03 854 32,452|07 785.5 35,347|16 784 29,792|17 869.4 39,123|21 486 18,468|25 148.5 6,682'.split('|')):
    day,q,a=s.split()
    name,rate=('缶・びん 収集運搬','45円/kg') if i%2 else ('可燃ごみ 収集運搬・処分','38円/kg')
    wasteitem(r,1,'8/'+day,name,q,'kg',rate,a)
wasteitem(r,1,'','車両費（2t車）','2','回','6,500円','13,000')
tax(r,'17,486',1)

d=doc('fca3b6af15','water','みずほ台市上下水道局','上下水道料金 請求明細（施設別一覧）')
for idx,s in enumerate('''みずほ台駅前店 05-329-4632 22 4,626
みずほ台東口店 05-384-8279 48 12,504
緑町店 05-366-5774 195 73,305
南町店 05-352-1490 82 25,548
北町店 05-393-6432 59 16,521
中央通り店 05-377-3055 73 21,827
市役所前店 05-377-2998 39 10,867
みずほ台西店 05-338-3387 78 24,032
緑町第二店 05-328-5897 52 14,178
台町店 05-369-9381 16 3,378
栄町店 05-360-0891 77 23,653
本町店 05-349-6327 31 7,353
港南店 05-384-9061 173 64,967
汐見町店 05-323-5215 12 2,116
あさひ中央店 05-388-7575 70 21,000
あさひ東店 05-349-4865 14 3,682
流通団地店 05-309-4936 72 21,448
工業団地店 05-302-6603 45 12,685
みずほ台北店 05-335-0230 166 62,314
南町第二店 05-312-4604 81 25,169
駅南店 05-308-9564 54 14,936
公園通り店 05-393-8510 53 14,557'''.splitlines()):
    p=1 if idx<12 else 2
    site,cust,q,a=s.split()
    r=record(d)
    dates(r,'発行日 令和7年7月18日','ご使用期間 令和7年6月10日～令和7年7月9日（全拠点共通）','請求月 令和7年7月分')
    row=f'{idx+1} {site} {cust}'
    put(r,'site_name',site,row,p)
    put(r,'customer_number',cust,row,p)
    cells='使用水量(m³) 請求金額(円)\n'+q+' '+a
    put(r,'usage_amount',num(q),cells,p)
    put(r,'usage_unit','m3',cells,p)
    put(r,'billed_amount',num(a),cells,p)
total(d,'頁計（このページ）','237,792','使用水量(m³) 請求金額(円)\n頁計（このページ） 772 237,792',1,'772','m3')
total(d,'合計（22栓）','480,666','使用水量(m³) 請求金額(円)\n合計（22栓） 1,512 480,666',2,'1,512','m3')

documents.sort(key=lambda d:d['file_name'])
for d in documents:
    for idx,r in enumerate(d['records']):
        rows=r['line_items']
        if rows:
            actual=sum(i['amount'] for i in rows)
            billed=r['billed_amount']
            if actual!=billed:
                pg=r['evidence']['billed_amount']['page']
                issue(d,'inconsistent_values','billed_amount',idx,f'{pg}頁の印字請求額は{billed:,}円。加算対象の明細合計は{actual:,}円で、差額が{abs(actual-billed):,}円ある。請求額と各明細は印字値を保持した。')
            weights=[Decimal(str(i['quantity'])) for i in rows if i.get('quantity_unit')=='kg']
            if weights:
                assert sum(weights)==Decimal(str(r['usage_amount'])),(d['file_name'],sum(weights),r['usage_amount'])
    for t in d['totals']:
        group=d['records'][:12] if t['label']=='頁計（このページ）' else d['records']
        assert sum(r['billed_amount'] for r in group)==t['amount'],(d['file_name'],t)
        if 'usage_amount' in t:
            assert sum(Decimal(str(r['usage_amount'])) for r in group)==Decimal(str(t['usage_amount'])),t
    print(d['file_name'],len(d['records']),[len(r['line_items']) for r in d['records']],d['status'],[i['detail'] for i in d['review_reasons']])

data={'schema_version':'1.0','documents':documents}
schema=json.loads(Path('spec/invoice_extraction.schema.json').read_text())
jsonschema.Draft202012Validator(schema).validate(data)
assert sorted(p.name for p in Path('input').glob('*.pdf'))==[d['file_name'] for d in documents]
for d in documents:
    with fitz.open(Path('input')/d['file_name']) as pdf:
        evidence=list(d['evidence'].values())+[t['evidence'] for t in d['totals']]
        for idx,r in enumerate(d['records']):
            assert set(r['evidence'])=={k for k in fields if r[k] is not None}
            evidence+=list(r['evidence'].values())+[i['evidence'] for i in r['line_items']]
            for k in ['site_name','customer_number','target_month','usage_amount','usage_unit','billed_amount']:
                if r[k] is None:assert any(i['field']==k and i['record_index']==idx for i in d['review_reasons'])
        assert all(1<=e['page']<=len(pdf) and e['text'].strip() for e in evidence)
Path('output/results.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n')
