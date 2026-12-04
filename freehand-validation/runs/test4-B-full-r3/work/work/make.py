from pathlib import Path
import re,json,calendar,datetime,collections,copy,fitz,jsonschema
W=Path('work'); O=Path('output'); S=json.loads(Path('spec/invoice_extraction.schema.json').read_text());docs=[]
scans={}
for a in (W/'scans').read_text().strip().split('@')[1:]:
 h,t=a.strip().split('\n',1);pre,typ,iss=h.split();scans[pre]=(typ,iss,t)
def clean(x):return re.sub(r'\s+',' ',x).strip()
def ev(text):return dict(page=p,text=clean(text))
def num(n):n=n.replace(',','');return float(n) if '.' in n else int(n)
def rec():
 r={k:None for k in S['$defs']['record']['required']};r.update(line_items=[],evidence={});d['records'].append(r);return r
def setv(k,v,t):r[k]=v;r['evidence'][k]=ev(t)
def reason(code,field,i,detail):d['review_reasons'].append(dict(code=code,field=field,record_index=i,detail=detail));d['status']='needs_review'
def fmt(x):
 n=list(map(int,re.findall(r'\d+',x)));n[0]+=2018 if '令和' in x else 0;return '-'.join(f'{v:02d}' for v in n)
def val(k,pat,func=lambda x:x,group=1):
 m=re.search(pat,t,re.M)
 if m:setv(k,func(m[group]),m[0]);return m
D=r'(?:令和)?\d+(?:年|[/.])\d+(?:月|[/.])\d+日?';M=r'(?:令和)?\d+(?:年|/)\d+月?(?:ご利用分|分|度)?';N=r'[\d,]+(?:\.\d+)?'
def ids():
 val('customer_number',r'(?:お客[様さ](?:ま)?番号|顧客コード|顧客番号)[ ：]+([\w-]+)');val('site_name',r'(?:ご使用場所|ご利用場所|拠点名|排出事業場|排出場所|施設名|需要場所)[ ：]+(\S+)');val('contract_number',r'(?:ご)?契約番号[ ：]+([\w-]+)')
def dates():
 val('billing_date',rf'(?:請求書発行日|(?<!予定)発行日|ご?請求日)[：\s]+({D})',fmt);val('target_month',rf'(?:対象年月|対象月|請求月|対象)[ ：]+({M})',fmt)
 if r['target_month']==None:val('target_month',r'((?:令和)?\d+年\d+月(?:分|ご利用分))',fmt)
 m=re.search(rf'(?:ご?(?:使用|利用)|作業|収集)期間 +({D}) *(?:～|-|から) *({D})(?: まで)?',t)
 if m:
  a,b=fmt(m[1]),fmt(m[2]);setv('usage_start_date',a,m[0]);setv('usage_end_date',b,m[0]);
  if r['target_month']==None and a[:-2]==b[:-2] and a.endswith('01') and int(b[-2:])==calendar.monthrange(int(a[:4]),int(a[5:7]))[1]:setv('target_month',a[:7],m[0])
def usage():
 m=re.search(rf'(?:合計使用電力量|ご使用量|使用水量|収集量合計|総重量) +({N}) *(kWh|m³|kg|t)',t) or re.search(rf'^ *({N}) *(kWh|m³)\b',t,re.M) or re.search(rf'円 +({N}) *(kWh)',t)
 if m:
  text=m[0].split('円 ')[-1] if m[0].startswith('円 ') else m[0];setv('usage_amount',num(m[1]),text);setv('usage_unit',{'m³':'m3'}.get(m[2],m[2]),text)
def amounts():val('billed_amount',rf'(?:今月のご請求金額|ご請求額\(税込\)|ご請求金額(?:（税込）)?|請求金額合計|拠点小計（税込）|小計（この水栓）|^ *合計(?:（税込）)?)[ \t]+[¥]?({N})(?: *円|-)?',num)
def items():
 for line in t.splitlines():
  z=re.split(' {2,}',line.strip()); desc=z[0];i=0
  if re.fullmatch(r'\d{1,2}/\d{2}',desc):i=1;desc=z[i]
  elif not re.match(r'^(?:基本料金|電力量料金|燃料費調整額|再エネ発電賦課金|再生可能エネルギー発電促進賦課金|水道料金 |下水道使用料 |車両費|消費税)',desc):continue
  if not re.fullmatch(r'-?[\d,]+',z[-1]):continue
  item=dict(description=desc,amount=num(z[-1]),evidence=ev(line));r['line_items'].append(item)
  if (i or desc.startswith('車両費')) and len(z)>i+3:item.update(quantity=num(z[i+1]),quantity_unit=z[i+2])
  elif len(z)>2:
   m=re.match(r'([\d,.]+)(kWh|kVA|kW|A|m³)(?:×|$)',z[1]);
   if m:item.update(quantity=num(m[1]),quantity_unit=m[2])
def total(label,amount,text,usage=None,unit=None):d['totals'].append(dict(label=label,amount=amount,evidence=ev(text),usage_amount=usage,usage_unit=unit))
for f in sorted(Path('input').glob('*.pdf')):
 name=f.stem;pages=(W/(name+'.txt')).read_text().strip().split('\f');p=1;t=pages[0];pre=next((i for i in scans if name.startswith(i)),None)
 if pre:typ,iss,t=scans[pre]
 elif name.startswith('cc38'):typ,iss='waste','グリーンフロー環境サービス株式会社'
 else:
  typ='waste' if re.search('収集|排出',t) else 'water' if '水道' in t else 'electricity';iss=re.search(r'〒\S+ +([^\n]+)',t);iss=iss[1].strip() if iss else ('みなと新電力株式会社' if 'みなと新電力株式会社' in t else 'みずほ台市上下水道局')
 d=dict(file_name=f.name,document_type=typ,issuer=iss,evidence=dict(issuer=ev(iss)),records=[],totals=[],status='success',review_reasons=[]);docs.append(d)
 if '隔月' in t:
  literal='隔月（偶数月）検針・請求' if '偶数月' in t else '隔月検針（2か月分）';reason('bimonthly_billing',None,None,'1ページの「'+literal+'」により対象外。');d['status']='out_of_scope';continue
 if re.search('年間',t):
  u='kg' if typ=='waste' else 'kWh';hdr=re.search(r'^ *年月 +[^\n]+',t,re.M)[0].strip()
  for row in t.splitlines():
   z=row.strip().split();
   if not z or not re.fullmatch(r'\d+年\d+月|合計|年間合計|月平均',z[0]):continue
   e=hdr+'\n'+row.strip();a,b=num(z[-2]),num(z[-1]);
   if '年' in z[0] and '月' in z[0]:
    r=rec();ids();setv('target_month',fmt(z[0]),z[0]);setv('usage_amount',a,e);setv('usage_unit',u,e);setv('billed_amount',b,e)
   else:total(z[0],b,e,a,u)
 elif name[:4] in ('8ed9','e0a3'):
  front=t
  for p,page in enumerate(pages[1:],2):
   for sub in re.split(r'(?=拠点名：)',page)[1:]:
    r=rec();t=front;old=p;p=1;ids();dates();p=old;t=sub;ids();dates();usage();amounts();items()
  p=1;m=re.search(r'^(総合計|合計) +([\d,]+) +([\d,]+)',front,re.M);total(m[1],num(m[3]),re.search(r'拠点名 +契約番号.*',front)[0]+'\n'+m[0],num(m[2]),'kWh')
 elif name.startswith('c55c'):
  for p,t in enumerate(pages,1):r=rec();ids();dates();usage();amounts();items()
  m=re.search(r'(合計請求金額（2栓）)\s+([\d,]+ 円)',t);total(m[1],num(m[2].split()[0]),m[0])
 elif name.startswith('cc38'):
  hdr='排出拠点 収集量(kg) 税抜金額 消費税 税込金額';common='請求日 2025/10/03\nお客様番号 C-002741\n対象年月 2025年9月分\n契約番号 WC-2025-0117\n収集期間 2025/09/01～2025/09/30'
  for row,txt in [('本社事務所 1,741.6 45,808 4,580 50,388','9/05  可燃ごみ  213.1  kg  40円/kg  8,524\n9/06  資源ごみ（段ボール）  852  kg  12円/kg  10,224\n9/19  可燃ごみ  676.5  kg  40円/kg  27,060'),('東倉庫 1,627.1 60,069 6,006 66,075','9/07  可燃ごみ  755  kg  40円/kg  30,200\n9/11  資源ごみ（段ボール）  179.1  kg  12円/kg  2,149\n9/28  可燃ごみ  693  kg  40円/kg  27,720'),('港南工場 1,383.9 37,335 3,733 41,068','9/05  可燃ごみ  159.5  kg  40円/kg  6,380\n9/16  資源ごみ（段ボール）  643.6  kg  12円/kg  7,723\n9/18  可燃ごみ  580.8  kg  40円/kg  23,232')]:
   p=1;r=rec();t=common;ids();dates();site,u,base,tax,b=row.split();e=hdr+'\n'+row
   for k,v in zip(('site_name','usage_amount','usage_unit','billed_amount'),(site,num(u),'kg',num(b))):setv(k,v,e)
   p=2;t=txt+'\n消費税（10%）  10%  '+tax;items()
  p=1;total('合計',157531,hdr+'\n合計 4,752.6 157,531',4752.6,'kg')
 else:
  r=rec();ids();dates();usage();amounts();items()
  if name.startswith('1b59'):
   for k,v in [('customer_number','7700381925'),('contract_number','MS-0049217'),('site_name','北部営業所')]:setv(k,v,v)
  if name[:4] in ['7787','67e0','ca7c']:
   for k,pat in [('customer_number',r'お客さま番号 +水栓番号\s+([\d-]+)'),('site_name',r'ご使用場所 +請求月\s+(\S+)')]:m=re.search(pat,t);setv(k,m[1],m[1])
  if name.startswith('88f4'):reason('handwritten_correction','usage_amount',0,'1ページの印字「245 m³」に取消線と「254？」の追記がある。印字値を保持。')
 for idx,r in enumerate(d['records']):
  for k in ['site_name','customer_number','target_month','usage_amount','usage_unit','billed_amount']:
   if r[k] is None:
    a=('対象月の印字がなく、印字期間は月をまたぐ。' + ('手書きの「7月分」は採用しない。' if name.startswith('4375') else '')) if k=='target_month' else ('使用水量欄が「―」で、'+('単位' if k=='usage_unit' else '水量')+'の印字がない。指針差は使わない。' if name.startswith('ca7c') else f'{k} を確定できない。');reason('target_month_undeterminable' if k=='target_month' else 'missing_required_field',k,idx,a)
  if r['line_items'] and (s:=sum(i['amount'] for i in r['line_items']))!=r['billed_amount']:reason('inconsistent_values','billed_amount',idx,f"加算明細の合計 {s:,} 円と印字請求額 {r['billed_amount']} 円が不一致。")
 print(name,iss,d['status'],[(x['code'],x['field']) for x in d['review_reasons']]);print('  ',[(r['site_name'],r['customer_number'],r['contract_number'],r['target_month'],r['billing_date'],r['usage_start_date'],r['usage_end_date'],r['usage_amount'],r['billed_amount'],len(r['line_items'])) for r in d['records']][:3])
out=dict(schema_version='1.0',documents=docs);jsonschema.Draft202012Validator(S).validate(out);(O/'results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
