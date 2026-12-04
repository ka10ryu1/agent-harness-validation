import re,json,glob,calendar
from pathlib import Path
from copy import deepcopy
D=[]; keys='site_name customer_number contract_number billing_date usage_start_date usage_end_date target_month usage_amount usage_unit billed_amount'.split()
def ev(t,p=1):return dict(page=p,text=t)
def doc(pre,typ,iss):
 global d
 f=next(Path('input').glob(pre+'*.pdf'));d=dict(file_name=f.name,document_type=typ,issuer=iss,evidence={'issuer':ev(iss)},records=[],totals=[],status='success',review_reasons=[]);D.append(d)
def rec():
 global r
 r={**dict.fromkeys(keys),'evidence':{},'line_items':[]};d['records'].append(r)
def put(k,v,t,p=1):r[k]=v;r['evidence'][k]=ev(t,p)
def ident(s,c,k=None,p=1,labels=('ご使用場所','お客様番号','契約番号')):
 for fld,v,label in zip(keys,(s,c,k),labels):
  if v is not None:put(fld,v,label+' '+v,p)
def num(s):return float(s.replace(',','')) if '.' in s else int(s.replace(',',''))
def norm(s):
 m=re.search(r'(令和)?(\d+)[年/](\d+)(?:[月/](\d+))?',s);a,b,c,e=m.groups();return f'{int(b)+(2018 if a else 0):04}-{int(c):02}'+(f'-{int(e):02}' if e else '')
def dates(b,m,u,p=1):
 if b:put(keys[3],norm(b),b,p)
 if m:put(keys[6],norm(m)[:7],m,p)
 if u:
  a,z=re.split(r'～|〜|から| - ',u);put(keys[4],norm(a),u,p);put(keys[5],norm(z),u,p)
def usage(n,unit,t,p=1):put(keys[7],num(n),t,p);put(keys[8],unit,t,p)
def bill(n,t,p=1):put(keys[9],num(n),t,p)
def item(desc,a,txt=None,p=1,q=None,unit=None):
 it=dict(description=desc,amount=num(a),evidence=ev(txt or (desc+' '+a),p));r['line_items'].append(it)
 if q is not None:it.update(quantity=num(q),quantity_unit=unit)
def total(l,a,n,u,t,p=1):d['totals'].append(dict(label=l,amount=num(a),usage_amount=num(n) if n else None,usage_unit=u,evidence=ev(t,p)))
def reason(code,field,msg,i=0):d.update(status='needs_review');d['review_reasons'].append(dict(code=code,field=field,detail=msg,record_index=i))
def wat(us,bl,amounts):usage(us,'m3','使用水量 '+us+' m³');bill(bl,'ご請求金額 '+bl+' 円');witems(amounts)
def witems(amounts,p=1):
 for n,a in zip(['水道料金 基本料金','水道料金 従量料金','下水道使用料 基本使用料','下水道使用料 従量使用料'],amounts.split()):item(n,a,p=p)
Ele=['基本料金',*[f'電力量料金（第{i}段階）' for i in range(1,4)],'燃料費調整額','再エネ発電賦課金']
def eitems(amounts,cols,ds=Ele,p=1):
 for n,a,c in zip(ds,amounts.split(),cols.split()):item(n,a,' '.join([n,c,a]),p)
doc('2be','electricity','北陽エナジー株式会社');rec();ident('いずみ第三工場','00087455','HV-31-000917',labels=('需要場所','顧客番号','契約番号'));dates('請求書発行日 令和7年9月10日','令和7年8月分の電気料金','使用期間 令和7年8月1日～令和7年8月31日');usage('74,210','kWh','合計使用電力量 74,210 kWh');bill('2,237,304','ご請求金額 ¥2,237,304-');eitems('411,684 1,295,706 31,168 295,355 203,391','260kW×1,820.00円×(185-98)/100 74,210kWh×17.46円 74,210kWh×+0.42円 74,210kWh×3.98円 10%',['基本料金','電力量料金','燃料費調整額','再生可能エネルギー発電促進賦課金','消費税等相当額'])
doc('654','water','西海県いずみ広域水道企業団');rec();ident('ひかり台第二クリニック','0233-18-9156',labels=('ご使用場所','お客さま番号'));dates('発行日 2025年11月6日','請求月 2025年10月分','使用期間 2025年9月26日～2025年10月27日');wat('36','9,178','1,170 4,108 560 3,340')
doc('a3b','water','西海県いずみ広域水道企業団');rec();ident('いずみ北口ビル','0207-61-3352',labels=('ご使用場所','お客さま番号'));dates('発行日 令和7年10月6日','請求月 令和7年9月分','使用期間 令和7年8月27日～令和7年9月25日');wat('73','22,917','1,950 11,082 560 9,325')
doc('9b4','electricity','みなと新電力株式会社');rec();ident('あさひ西営業所',None,'MS-0071824',labels=('ご利用場所','','ご契約番号'));dates('ご請求日 2025年11月25日','2025年11月ご利用分','ご利用期間 2025年10月22日 - 2025年11月20日');usage('468','kWh','ご使用量 468 kWh');bill('19,485','今月のご請求金額 19,485 円');eitems('1,558 3,576 6,552 6,802 -865 1,862','50A 120kWh×29.80円 180kWh×36.40円 168kWh×40.49円 468kWh×-1.85円 468kWh×3.98円');reason('illegible_value','customer_number','1ページのお客さま番号欄が「経理へ回付」の付箋で覆われ、番号を判読できない。')
doc('b8c','electricity','東和電力サービス株式会社');rec();ident('みなと第二倉庫','0012773041','K-2201-11308');dates('請求日 令和8年1月20日','対象年月 令和8年1月分','ご使用期間 令和7年12月12日 ～ 令和8年1月13日');usage('1,468','kWh','ご使用量 1,468 kWh');bill('64,547','ご請求金額（税込） 64,547 円');eitems('4,676 3,576 6,552 47,292 -3,391 5,842','15kVA 120kWh×29.80円 180kWh×36.40円 1168kWh×40.49円 1468kWh×-2.31円 1468kWh×3.98円')
doc('ba1','electricity','北陽エナジー株式会社');rec();ident('いずみ東営業所','0031288417','HY-0072-305');dates('請求日 2025年10月17日','対象年月 2025年10月分','ご使用期間 2025年9月9日 ～ 2025年10月8日');usage('733','kWh','ご使用量 733 kWh');bill('34,089','合計 34,089');eitems('3,117 3,576 6,552 17,532 395 2,917','10kVA 120kWh×29.80円 180kWh×36.40円 433kWh×40.49円 733kWh×+0.54円 733kWh×3.98円')
def waste_rows(rows,desc,pg=1):
 for row in rows.strip().splitlines():
  date,di,q,unit,price,a=row.split();n=desc[int(di)];item(n,a,' '.join([date,n,q,unit,price,a]).strip(),pg,q,unit)
doc('d76','waste','株式会社クリーンリンク環境');rec();ident('みなと第五倉庫','C-000744','WC-2025-0412',labels=('排出事業場','顧客コード','契約番号'));dates('請求日 2025年9月4日','対象月 2025年8月分','作業期間 2025年8月1日～2025年8月31日');usage('3,927.4','kg','収集量合計 3,927.4 kg');bill('192,350','合計 192,350');waste_rows('''8/03 0 854 kg 38円/kg 32,452
8/07 1 785.5 kg 45円/kg 35,347
8/16 0 784 kg 38円/kg 29,792
8/17 1 869.4 kg 45円/kg 39,123
8/21 0 486 kg 38円/kg 18,468
8/25 1 148.5 kg 45円/kg 6,682''',['可燃ごみ 収集運搬・処分','缶・びん 収集運搬']);item('車両費（2t車）','13,000','車両費（2t車） 2 回 6,500円 13,000',1,'2','回');item('消費税（10%）','17,486','消費税（10%） 10% 17,486')
doc('b146','waste','エコサイクル産業株式会社');rec();ident('いずみ配送第二センター','E-0093318','EC-2024-207',labels=('排出場所','お客様番号','契約番号'));put(keys[3],'2025-07-07','発行日 2025.07.07');dates(None,'対象年月 2025年6月',None);put(keys[4],'2025-06-01','収集期間 2025.06.01-2025.06.30');put(keys[5],'2025-06-30','収集期間 2025.06.01-2025.06.30');usage('2,486.1','kg','総重量 2,486.1 kg');bill('137,270','ご請求額(税込) 137,270 円');waste_rows('''6/01 0 279 kg 36円/kg 10,044
6/05 1 653.1 kg 61円/kg 39,839
6/14 0 315.4 kg 36円/kg 11,354
6/18 1 758.6 kg 61円/kg 46,274
6/20 0 480 kg 36円/kg 17,280''',['一般廃棄物（可燃）','一般廃棄物（不燃）']);item('消費税（10%）','12,479','消費税（10%） 10% 12,479')
doc('5f4','waste','グリーンフロー環境サービス株式会社');rec();ident('ひかり第三センター','G-008813','GF-2025-0733',labels=('排出事業場','顧客コード','契約番号'));dates('請求日 2025/12/05','対象月 2025年11月分','収集期間 2025/11/01～2025/11/30');usage('8,553.5','kg','収集量合計 8,553.5 kg',2);bill('334,964','ご請求金額（税込） ¥334,964');desc=['廃プラスチック類 処分','可燃ごみ 収集運搬','段ボール 収集運搬'];price=['48円/kg','34円/kg','15円/kg']
for p,rows in enumerate(['''01 0 365.8 17,558
02 1 255 8,670
05 1 316.1 10,747
06 2 325 4,875
06 1 590.4 20,073
08 2 339.2 5,088
08 0 122 5,856
10 2 57 855
10 1 575.6 19,570
12 1 312 10,608
12 2 332.5 4,987
13 1 347 11,798
13 0 406.1 19,492
14 2 367.6 5,514
14 1 312.4 10,621
15 1 224 7,616
18 0 220.8 10,598''','''18 1 217.1 7,381
19 0 220.8 10,598
19 1 269 9,146
20 0 454 21,792
21 2 148 2,220
22 0 379 18,192
23 1 585 19,890
25 1 473 16,082
27 2 339.1 5,086'''],1):
 for line in rows.splitlines():
  day,i,q,a=line.split();waste_rows(f'11/{day} {i} {q} kg {price[int(i)]} {a}',desc,p)
item('車両費（4t車）','19,600','車両費（4t車） 2 回 9,800円 19,600',2,'2','回');item('消費税（10%）','30,451','消費税（10%） 10% 30,451',2)
doc('7a02','water','あさひ市水道部');
for p,(s,c,n,b,a) in enumerate([('ひかり駅前店','05-220-1187','31','7,663','1,170 3,293 560 2,640'),('ひかり駅前2号店','05-220-1178','44','12,382','1,950 5,412 560 4,460'),('ひかり駅前店 別館','05-202-1187','18','3,854','1,170 1,244 560 880')],1):
 rec();ident(s,c,p=p,labels=('ご使用場所','お客さま番号'));dates('発行日 令和7年9月8日','請求月 令和7年8月分','使用期間 令和7年7月29日～令和7年8月27日',p);usage(n,'m3','使用水量 '+n+'m³',p);bill(b,'小計（この水栓） '+b,p);witems(a,p)
total('合計請求金額（3栓）','23,899',None,None,'合計請求金額（3栓） 23,899 円',3)
doc('697','waste','株式会社クリーンリンク環境');
for s,n,b,t,rows in [('本社事務所','1,954.2','78,271','7,115','''10/14 0 861.9 kg 40円/kg 34,476
10/16 1 250.4 kg 12円/kg 3,004
10/17 0 841.9 kg 40円/kg 33,676'''),('西倉庫','1,151.2','41,344','3,758','''10/03 0 200 kg 40円/kg 8,000
10/12 1 302.2 kg 12円/kg 3,626
10/28 0 649 kg 40円/kg 25,960'''),('港南第二工場','1,726','51,716','4,701','''10/01 0 663 kg 40円/kg 26,520
10/16 1 786.6 kg 12円/kg 9,439
10/24 0 276.4 kg 40円/kg 11,056''')]:
 rec();ident(s,'C-003318','WC-2025-0261',labels=('排出拠点','お客様番号','契約番号'));dates('請求日 2025/11/05','対象年月 2025年10月分','収集期間 2025/10/01～2025/10/31');usage(n,'kg','排出拠点 収集量(kg)\n'+s+' '+n);bill(b,'拠点計（税込） '+b,2);waste_rows(rows,['可燃ごみ','資源ごみ（段ボール）'],2);item('消費税（10%）',t,'消費税（10%） 10% '+t,2)
total('合計','171,331','4,831.4','kg','排出拠点 収集量(kg) 税抜金額 消費税 税込金額\n合計 4,831.4 171,331')
doc('fca','water','みずほ台市上下水道局');
for i,l in enumerate('''みずほ台駅前店 05-329-4632 22 4,626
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
 s,c,n,b=l.split();p=1+(i>=12);rec();ident(s,c,p=p,labels=('施設名','お客さま番号'));dates('発行日 令和7年7月18日','請求月 令和7年7月分','ご使用期間 令和7年6月10日～令和7年7月9日（全拠点共通）');t=f'使用水量(m³) 請求金額(円)\n{n} {b}';usage(n,'m3',t,p);bill(b,t,p)
for l,a,n,p in [('頁計（このページ）','237,792','772',1),('合計（22栓）','480,666','1,512',2)]:total(l,a,n,'m3',f'使用水量(m³) 請求金額(円)\n{l} {n} {a}',p)
def pdftext():return Path('tmp',d['file_name'][:-4]+'.txt').read_text()
def parse_items(text,p):
 for l in text.splitlines():
  l=l.strip();cs=re.split(r'\s{2,}',l)
  if cs[0] in Ele+['電力量料金','消費税等（10%）']:item(cs[0],cs[-1],' '.join(cs),p)
def parse_w():
 for p,pg in enumerate(pdftext().split('\f'),1):
  for l in pg.splitlines():
   l=l.strip();cs=re.split(r'\s{2,}',l);t=' '.join(cs)
   if re.fullmatch(r'\d+/\d+',cs[0]):
    dt,n,q,u,pr,a=cs;item(n,a,t,p,q,u)
   elif cs[0].startswith('車両費'):n,q,u,pr,a=cs;item(n,a,t,p,q,u)
   elif cs[0].startswith('消費税（'):item(cs[0],cs[-1],t,p)
doc('07f','waste','エコサイクル産業株式会社');rec();ident('いずみ食品第二工場','E-0120577','EC-2025-077',labels=('排出事業場','お客様番号','契約番号'));dates('請求日 2025年10月7日','対象月 2025年9月分','収集期間 2025年9月1日～2025年9月30日');usage('17,391','kg','収集量合計 17,391 kg',3);bill('847,347','ご請求金額（税込） ¥847,347');parse_w()
doc('4c2','waste','株式会社クリーンリンク環境');rec();ident('あさひ第二倉庫','C-000861','WC-2025-0533',labels=('排出事業場','顧客コード','契約番号'));dates('請求日 2025/10/24',None,'収集期間 2025/09/16～2025/10/15');usage('1,767.7','kg','収集量合計 1,767.7 kg');bill('93,619','ご請求金額（税込） ¥93,619');parse_w();reason('target_month_undeterminable','target_month','対象月の印字がなく、収集期間「2025/09/16～2025/10/15」は暦月と一致しない。')
doc('10d','electricity','東和電力サービス株式会社');
for m in re.finditer(r'^\s*(\d+)\s+(\S+)\s+(\d{10})\s+(TW-[\d-]+)\s+(.*?)([\d,]+)\s+([\d,]+) *$',pdftext(),re.M):
 i,s,c,k,_,n,b=m.groups();rec();t=' '.join(m.group().split());
 for fld,v in zip(keys,(s,c,k)):put(fld,v,t)
 dates('ご請求日 2025年11月12日','対象年月 2025年10月分','ご使用期間 2025年10月1日～2025年10月31日（全拠点共通）');t='使用量(kWh) 請求金額(円)\n'+t;usage(n,'kWh',t);bill(b,t)
total('合計','2,163,340','66,813','kWh','使用量(kWh) 請求金額(円)\n合計 66,813 2,163,340')
doc('7ac','electricity','さくら電灯合同会社');
for p,pg in enumerate(pdftext().split('\f')[1:],2):
 for z in pg.split('ご使用場所：')[1:]:
  s,c=re.match(r'(.*?)\s+お客様番号：(\d+)',z).groups();k=re.search(r'契約番号\s+(\S+)',z)[1];n=re.search(r'ご使用量\s+([\d,]+) kWh',z)[1];b=re.search(r'拠点小計（税込）\s+([\d,]+)',z)[1];rec();put(keys[0],s,'ご使用場所：'+s,p);put(keys[1],c,'お客様番号：'+c,p);put(keys[2],k,'契約番号 '+k,p);dates('ご請求日 令和7年12月10日','対象年月 令和7年11月分',None);dates(None,None,'ご使用期間 令和7年10月29日～令和7年11月27日',p);usage(n,'kWh','ご使用量 '+n+' kWh',p);bill(b,'拠点小計（税込） '+b,p);parse_items(z,p)
d['records'].sort(key=lambda r:['第一工場','第1工場 別棟','第一工場 資材倉庫','第二工場'].index(r['site_name']));total('総合計','796,789','26,783','kWh','使用量(kWh) 請求金額(円)\n総合計 26,783 796,789')
doc('b2b','electricity','東和電力サービス株式会社');rec();ident('港北営業所','0012560981','K-2201-07720');dates('請求日 2025年7月18日','対象年月 2025年7月分','ご使用期間 2025年6月12日 ～ 2025年7月11日');usage('902','kWh','ご使用量 902 kWh');bill('42,319','ご請求金額（税込） 42,319 円');parse_items(pdftext(),1)
doc('aea','water','あさひ市水道部');reason('bimonthly_billing',None,'1ページの区分に「隔月検針（2か月分）」と明記されているため、月別に分割しない。',None);d['status']='out_of_scope'
doc('604','water','みずほ台市上下水道局');rec();ident('みずほ台東倉庫','03-118-3307',labels=('ご使用場所','お客さま番号'));dates('発行日 2025年12月16日','請求月 2025年12月分','使用期間 2025年11月8日～2025年12月8日');wat('58','17,232','1,950 8,022 560 6,810')
doc('a199','water','西海県いずみ広域水道企業団');rec();ident('いずみ南口店','0211-52-0174',labels=('施設名','お客様番号'));dates('請求日：2025年8月12日','対象 2025年8月','使用期間 2025年7月4日 から 2025年8月3日 まで');usage('41','m3','使用水量 41 m³');bill('11,473','請求金額合計 11,473');witems('1,950 4,923 560 4,040');
for it,col in zip(r['line_items'],['口径25mm','41m³','','41m³']):
 if col:it['evidence']['text']=it['description']+' '+col+' '+format(it['amount'],',')
D.sort(key=lambda d:d['file_name']);
for d in D:
 for i,r in enumerate(d['records']):
  its=r['line_items'];s=sum(t['amount'] for t in its)
  if its and s!=r['billed_amount']:reason('inconsistent_values','billed_amount',f"印字された内訳の和 {s:,} 円と、請求金額 {r['billed_amount']:,} 円が一致しない。いずれも印字値のまま記録した。",i)
 print(d['file_name'],len(d['records']),sum(len(r['line_items']) for r in d['records']),d['review_reasons'])
for d in D:
 for r in d['records']:
  for k in (keys[3:7]):assert r[k] is None or not r[k].endswith('-00'),r
res={'schema_version':'1.0','documents':D}
import jsonschema,fitz
jsonschema.Draft202012Validator(json.load(open('spec/invoice_extraction.schema.json'))).validate(res)
assert sorted(p.name for p in Path('input').glob('*.pdf'))==[d['file_name'] for d in D]
for d in D:
 pages=len(fitz.open('input/'+d['file_name']));es=list(d['evidence'].values())+[t['evidence'] for t in d['totals']];
 for r in d['records']:
  es+=list(r['evidence'].values())+[it['evidence'] for it in r['line_items']];assert {k for k in keys if r[k] is not None}==r['evidence'].keys()
  if d['status']=='success':assert all(r[k] is not None for k in (keys[:2]+keys[6:]))
 assert all(1<=e['page']<=pages for e in es)
Path('output/results.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n')
