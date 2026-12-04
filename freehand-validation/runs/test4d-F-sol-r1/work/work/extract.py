from pathlib import Path
import re,json,calendar,datetime as dt
from collections import Counter,defaultdict
from jsonschema import Draft202012Validator
P=Path('.'); W=P/'work'; O=P/'output'
fields=('site_name','customer_number','contract_number','billing_date','usage_start_date','usage_end_date','target_month','usage_amount','usage_unit','billed_amount')
mandatory=('site_name','customer_number','target_month','usage_amount','usage_unit','billed_amount')
D={}; checks=defaultdict(list); relations=[]; printed={}
num=r'[+−-]?\d[\d,]*(?:\.\d+)?'
date=r'(?:令和\s*\d{1,2}\s*年\s*\d{1,2}\s*月\s*\d{1,2}\s*日|\d{4}\s*(?:年|[/.-])\s*\d{1,2}\s*(?:月|[/.-])\s*\d{1,2}(?:\s*日)?)'
month=r'(?:令和\s*\d{1,2}|\d{4})\s*年\s*\d{1,2}\s*月(?:分|度)?'
units={'m³':'m3','㎥':'m3','m3':'m3','kWh':'kWh','kg':'kg','㎏':'kg','t':'t'}

def ev(t):return {'page':1,'text':t.strip()}
def new(n,kind,issuer=None,origin=None):
 d={'file_name':n+'.pdf','document_type':kind,'issuer':issuer,'status':'success','review_reasons':[],'records':[],'totals':[],'evidence':{'issuer':ev(origin or issuer)} if issuer else {}}
 D[n]=d;return d

def rec(d):
 r=dict.fromkeys(fields); r.update(line_items=[],evidence={}); d['records'].append(r);return r

def setv(r,k,v,t):
 assert v is not None and t and t.strip(), (k,v,t)
 r[k]=v;r['evidence'][k]=ev(t)

def value(s):
 s=s.replace(',','').replace('−','-');return float(s) if '.' in s else int(s)

def isodate(s):
 y,m,d=map(int,re.findall(r'\d+',s));return dt.date(y+2018 if '令和' in s else y,m,d).isoformat()
def isomonth(s):
 y,m=map(int,re.findall(r'\d+',s));return dt.date(y+2018 if '令和' in s else y,m,1).isoformat()[:7]

def period(r,text):
 a,b=re.findall(date,text)
 setv(r,'usage_start_date',isodate(a),text);setv(r,'usage_end_date',isodate(b),text)

def quantity(r,s,origin):
 m=re.search(rf'({num})\s*({"|".join(units)})',s); assert m, s
 setv(r,'usage_amount',value(m[1]),origin);setv(r,'usage_unit',units[m[2]],origin)

def compact(s):return re.sub(r' {2,}',' ',s.strip())
def split(s):return re.split(r' {2,}',s.strip())

def reason(d,code,detail,field=None,i=None,related=None):
 x={'code':code,'detail':detail}
 if field is not None:x['field']=field
 if i is not None:x['record_index']=i
 if related:x['related_files']=[n if n.endswith('.pdf') else n+'.pdf' for n in related]
 d['review_reasons'].append(x)
 if code in ('bimonthly_billing','not_booked_cross_document'):d['status']='out_of_scope'
 elif d['status']!='out_of_scope':d['status']='needs_review'

def item(r,desc,amt,orig,q=None,u=None):
 row={'description':desc,'amount':amt}
 if q is not None:row['quantity']=q;row['quantity_unit']=u
 row['evidence']=ev(orig);r['line_items'].append(row)

def allamt(d,text,kind,r):
 """Read charge rows only, bounded by the invoice table header and its printed total."""
 start={'electricity':'項目','water':'内訳','water2':'料金項目','waste':'日付'}[kind]
 ended=False; inside=False
 for l in text:
  cells=split(l)
  if not inside:
   if cells[0]==start:inside=True
   continue
  if 'うち消費税' in l: break
  if len(cells)<2 or not re.fullmatch(num,cells[-1]):continue
  if cells[0] in ('合計','請求金額合計'):
   if r['billed_amount'] is not None and r['billed_amount']!=value(cells[-1]):
    reason(d,'inconsistent_values',f'請求欄の印字 {r["billed_amount"]:,} 円と表の「{compact(l)}」が不一致。','billed_amount',d['records'].index(r))
   ended=True;break
  if cells[0]=='小計':continue
  desc=cells[0]; q=u=None
  if kind=='waste':
   if re.fullmatch(r'\d{1,2}/\d{1,2}',desc):cells=cells[1:];desc=cells[0]
   if len(cells)>=5 and re.fullmatch(num,cells[1]):q=value(cells[1]);u=cells[2]
  elif len(cells)>=3:
   m=re.match(rf'({num})\s*(kWh|kVA|kW|m³|㎥|m3|kg)(?:[×*]|$)',cells[1]);
   if m:q,u=value(m[1]),units.get(m[2],m[2])
  item(r,desc,value(cells[-1]),compact(l),q,u)
 assert inside and ended,(d['file_name'],kind)

def basic(text,kind):
 if kind=='electricity':
  i=next(i for i,l in enumerate(text) if l.strip()=='請求日'); prv='請求日 '+text[i+1].strip(); bd=re.search(date,prv)[0]
 else:
  pat= '発行日' if kind=='water' else '請求日';prv=re.search(rf'{pat}\s*[:：]?\s*{date}', '\n'.join(text))[0];bd=re.search(date,prv)[0]
 return bd,prv

def digital(n,txt):
 text=[l for l in txt.splitlines() if l.strip()]; title=text[0].strip()
 k=('electricity' if '電気' in title else 'water' if '水道' in title else 'waste')
 if title.endswith('（総括）'):
  issuer=split(text[1])[-1];d=new(n,k,issuer)
  ref=next(l for l in text if l.strip().startswith('ご請求日')).strip()
  bd=isodate(re.search(date,ref)[0]); l=next(l for l in text if l.startswith('対象年月')); a,b,c,e=split(l);mo=a+' '+b;pe=c+' '+e
  header=next(l for l in text if '使用量(kWh)' in l); h=split(header)
  for l in text[text.index(header)+1:]:
   cells=split(l)
   if cells[0]=='合計':
    d['totals'].append(dict(label=cells[0],usage_amount=value(cells[1]),usage_unit='kWh',amount=value(cells[2]),evidence=ev(h[-2]+' '+h[-1]+'\n'+compact(l))));break
   assert cells[0].isdigit(),cells
   r=rec(d); _,site,cust,ct,_,_,_,u,a=cells
   setv(r,'site_name',site,compact(l));setv(r,'customer_number',cust,compact(l));setv(r,'contract_number',ct,compact(l));setv(r,'billed_amount',value(a),h[-1]+'\n'+compact(l));quantity(r,u+' kWh',h[-2]+'\n'+compact(l));setv(r,'billing_date',bd,ref);period(r,pe);setv(r,'target_month',isomonth(b),mo)
  return
 if k=='electricity':
  issuer=split(text[1])[-1];d=new(n,k,issuer);r=rec(d)
  for pre,ks in [('お客様番号',('customer_number','contract_number')),('ご使用場所',('site_name',)),('ご使用期間',())]:
   a,b,c,e=split(next(l for l in text if l.startswith(pre)))
   for i,key in enumerate(ks): src,val=[(a+' '+b,b),(c+' '+e,e)][i];setv(r,key,val,src)
   if not ks:period(r,a+' '+b);setv(r,'target_month',isomonth(e),c+' '+e)
  i=next(i for i,l in enumerate(text) if l.strip().startswith('ご使用量')); u,a=split(text[i+1]);h1,h2=split(text[i]);quantity(r,u,h1+' '+u);setv(r,'billed_amount',value(re.search(num,a)[0]),h2+' '+a)
  allamt(d,text,k,r)
 elif k=='water' and title.startswith('水道料金'):
  issuer=split(text[1])[-1];d=new(n,k,issuer);r=rec(d)
  for label,keys in [('お客さま番号',('customer_number',)),('ご使用場所',('site_name','target_month')),('使用水量',('usage_amount','billed_amount'))]:
   i=next(i for i,l in enumerate(text) if l.strip().startswith(label)); ls=split(text[i]);vs=split(text[i+1]);
   for j,key in enumerate(keys):
    a,v=ls[j],vs[j];t=a+' '+v
    if key=='usage_amount':quantity(r,v,t)
    elif key=='billed_amount':setv(r,key,value(re.search(num,v)[0]),t)
    elif key=='target_month':setv(r,key,isomonth(v),t)
    else:setv(r,key,v,t)
  l=next(l for l in text if '使用期間' in l);period(r,compact(l[l.index('使用期間'):]))
  allamt(d,text,k,r)
 elif k=='water':
  issuer=split(text[0])[0];d=new(n,k,issuer);r=rec(d);k='water2'
  for label,field in [('お客様番号','customer_number'),('施設名','site_name'),('対象','target_month'),('使用期間','period'),('使用水量','usage_amount'),('請求金額合計','billed_amount')]:
   l=next(l for l in text if l.strip().startswith(label)); v=split(l)[-1];t=compact(l)
   if field=='period':period(r,t)
   elif field=='usage_amount':quantity(r,v,t)
   else:setv(r,field,{'target_month':isomonth,'billed_amount':value}.get(field,lambda x:x)(v),t)
  allamt(d,text,k,r)
 else:
  issuer=split(text[1])[-1];d=new(n,k,issuer);r=rec(d)
  for pre,label,field in [('顧客コード','顧客コード','customer_number'),('顧客コード','契約番号','contract_number'),('排出事業場','排出事業場','site_name'),('対象月','対象月','target_month'),('作業期間','作業期間','period'),('ご請求金額（税込）','ご請求金額（税込）','billed_amount'),('収集量合計','収集量合計','usage_amount')]:
   l=next(l for l in text if l.strip().startswith(pre));c=split(l);v=c[c.index(label)+1];t=label+' '+v
   if field=='period':period(r,t)
   elif field=='usage_amount':quantity(r,v,t)
   else:setv(r,field,{'target_month':isomonth,'billed_amount':lambda s:value(s.lstrip('¥￥'))}.get(field,lambda s:s)(v),t)
  allamt(d,text,k,r)
 bd,prv=basic(text,k);setv(r,'billing_date',isodate(bd),prv)

for f in sorted((P/'input').glob('*.pdf')):
 s=(W/'txt'/f'{f.stem}.txt').read_text();printed[f.stem]=s
 if s.strip():digital(f.stem,s)

# Transcriptions verified using native-raster OCR, column crops, and (for actual copies)
# comparison of the printed regions after geometric registration. Spaces separate cells.
water_desc=['水道料金 基本料金','水道料金 従量料金','下水道使用料 基本使用料','下水道使用料 従量使用料']
elec_tier=['基本料金','電力量料金（第1段階）','電力量料金（第2段階）','電力量料金（第3段階）','燃料費調整額','再エネ発電賦課金']
elec_low=['基本料金','電力量料金','燃料費調整額','再エネ発電賦課金','消費税等（10%）']

def read_amounts(r,labels,calcs,amounts):
 assert len(labels)==len(calcs)==len(amounts)
 for l,c,a in zip(labels,calcs,amounts):
  t=' '.join(filter(None,[l,c,a])); m=re.match(rf'({num})(kWh|kVA|kW|m³)(?:[×]|$)',c or '')
  item(r,l,value(a),t,value(m[1]) if m else None,units.get(m[2],m[2]) if m else None)

def raster_e(n,issuer,site,cust,ct,bd,pe,mo,u,a,ds,calc,amt):
 d=new(n,'electricity',issuer);r=rec(d)
 setv(r,'site_name',site,'ご使用場所 '+site);setv(r,'customer_number',cust,'お客様番号 '+cust);setv(r,'contract_number',ct,'契約番号 '+ct)
 setv(r,'billing_date',isodate(bd),'請求日 '+bd);period(r,'ご使用期間 '+pe);setv(r,'target_month',isomonth(mo),'対象年月 '+mo)
 quantity(r,u+' kWh','ご使用量 '+u+' kWh');setv(r,'billed_amount',value(a),'ご請求金額（税込） '+a+' 円')
 read_amounts(r,ds,calc,amt)

raster_e('1a33b0281a','みなと新電力株式会社','あさひ南営業所','7700733019','MS-0073301','2025/11/11','2025/10/01 ～ 2025/10/30','2025年10月分','1,420','63,506',elec_tier,
 ['10kVA','120kWh×29.80円','180kWh×36.40円','1120kWh×40.49円','1420kWh×-0.52円','1420kWh×3.98円'],['3,117','3,576','6,552','45,348','-738','5,651'])
raster_e('4724be9eda','東和電力サービス株式会社','あさひ北工場','0012930417','K-2201-13311','2025年11月7日','2025年10月3日 ～ 2025年11月3日','2025年10月分','3,120','112,905',elec_low,
 ['30kW×1,100.00円×(185-90)/100','3,120kWh×18.50円','3,120kWh×+0.37円','3,120kWh×3.98円','10%'],['31,350','57,720','1,154','12,417','10,264'])
raster_e('a8ab4eaa3e','さくら電灯合同会社','ひかり第一工場','0004471118','SD-118-4002','2025年11月12日','2025年10月1日 ～ 2025年10月31日','2025年10月分','9,820','292,804',elec_low,
 ['40kW×1,100.00円×(185-90)/100','9,820kWh×18.50円','9,820kWh×+0.37円','9,820kWh×3.98円','10%'],['41,800','181,670','3,633','39,083','26,618'])
raster_e('9de53ba1ab','東和電力サービス株式会社','港南第三工場','0012901733','K-2201-12210','2025年11月7日','2025年10月6日 ～ 2025年11月4日','2025年10月分','2,387','84,771',elec_low,
 ['20kW×1,100.00円×(185-90)/100','2,387kWh×18.50円','2,387kWh×+1.05円','2,387kWh×3.98円','10%'],['20,900','44,159','2,506','9,500','7,706'])
raster_e('b380323616','北陽エナジー株式会社','いずみ本町営業所','0031477520','HY-0072-480','令和7年11月17日','令和7年10月9日 ～ 令和7年11月7日','令和7年11月分','702','28,830',elec_tier+['前月分調整額（検針誤りによる精算）'],
 ['8kVA','120kWh×29.80円','180kWh×36.40円','402kWh×40.49円','702kWh×-2.31円','702kWh×3.98円','10月分 -40kWh'],['2,494','3,576','6,552','16,276','-1,621','2,793','-1,240'])
D['b380323616']['records'][0]['line_items'][-1].update(quantity=-40,quantity_unit='kWh')

def raster_w(n,issuer,site,cust,bd,pe,mo,u,a,amt):
 d=new(n,'water',issuer);r=rec(d)
 setv(r,'site_name',site,'ご使用場所 '+site);setv(r,'customer_number',cust,'お客さま番号 '+cust)
 setv(r,'billing_date',isodate(bd),'発行日 '+bd);period(r,'使用期間 '+pe);setv(r,'target_month',isomonth(mo),'請求月 '+mo)
 quantity(r,u+' m³','使用水量 '+u+' m³');setv(r,'billed_amount',value(a),'ご請求金額 '+a+' 円')
 read_amounts(r,water_desc,[None]*4,amt)

raster_w('48e8b34f20','みずほ台市上下水道局','緑町店','05-366-5774','令和7年8月18日','令和7年7月10日～令和7年8月7日','令和7年8月分','38','9,784',['1,170','4,434','560','3,620'])
for n in ['4e346dccc1','4e7da3151d']:
 raster_w(n,'西海県いずみ広域水道企業団','ひかり台第三クリニック','0233-18-9907','2025年8月6日','2025年6月27日～2025年7月28日','2025年7月分','66','19,484',['1,170','9,654','560','8,100'])
raster_w('c882dd620b','西海県いずみ広域水道企業団','いずみ港町倉庫','0233-27-4410','2025年10月6日','2025年8月13日～2025年9月11日','2025年9月分','47','13,291',['1,950','5,901','560','4,880'])
raster_w('d257daec41','みずほ台市上下水道局','みずほ台第二倉庫','03-118-4471','2025年10月27日','2025年9月9日～2025年10月8日','2025年10月分','47','13,291',['1,950','5,901','560','4,880'])

r=rec(new('96febcef4a','water','あさひ市水道部'))
setv(r,'site_name','あさひ中央第二店','施設名 あさひ中央第二店');setv(r,'customer_number','000732266','お客様番号 000732266')
setv(r,'billing_date','2025-09-19','請求日：2025年9月19日');period(r,'使用期間 2025年8月12日 から 2025年9月10日 まで');setv(r,'target_month','2025-09','対象 2025年9月')
quantity(r,'85 m³','使用水量 85 m³');setv(r,'billed_amount',27465,'請求金額合計 27,465')
read_amounts(r,water_desc,['口径25mm','85m³',None,'85m³'],['1,950','13,530','560','11,425'])

r=rec(new('b89c7dee6a','waste','エコサイクル産業株式会社'))
setv(r,'site_name','いずみ配送第二センター','排出場所 いずみ配送第二センター');setv(r,'customer_number','E-0093318','お客様番号 E-0093318');setv(r,'contract_number','EC-2024-207','契約番号 EC-2024-207')
setv(r,'billing_date','2025-11-07','発行日 2025.11.07');setv(r,'target_month','2025-10','対象年月 2025年10月');period(r,'収集期間 2025.10.01-2025.10.31')
quantity(r,'2,016.4 kg','総重量 2,016.4 kg');setv(r,'billed_amount',95486,'ご請求額(税込) 95,486 円')
for day,kind,q,rate,a in [('10/04','可燃','394.1','36','14,187'),('10/06','不燃','250.7','61','15,292'),('10/10','可燃','880.1','36','31,683'),('10/11','不燃','318','61','19,398'),('10/27','可燃','173.5','36','6,246')]:
 l=f'一般廃棄物（{kind}）';item(r,l,value(a),f'{day} {l} {q} kg {rate}円/kg {a}',value(q),'kg')
item(r,'消費税（10%）',8680,'消費税（10%） 10% 8,680')

# Validate record-level and printed totals without using calculations to populate fields.
for d in D.values():
 if d['issuer'] is None:reason(d,'missing_required_field','発行元の印字なし。','issuer')
 for i,r in enumerate(d['records']):
  if r['target_month'] is None and r['usage_start_date'] and r['usage_end_date']:
   a=dt.date.fromisoformat(r['usage_start_date']);b=dt.date.fromisoformat(r['usage_end_date'])
   if a.day==1 and a.replace(day=calendar.monthrange(a.year,a.month)[1])==b:
    setv(r,'target_month',a.isoformat()[:7],r['evidence']['usage_start_date']['text'])
  for f in mandatory:
   if r[f] is None:reason(d,'target_month_undeterminable' if f=='target_month' else 'missing_required_field',f'帳票に {f} を確定できる印字なし。',f,i)
  if r['line_items'] and r['billed_amount'] is not None:
   s=sum(l['amount'] for l in r['line_items']); b=r['billed_amount']
   if s!=b:reason(d,'inconsistent_values',f'加算明細の合計 {s:,} 円と印字の請求金額 {b:,} 円が不一致。','billed_amount',i)
 for total in d['totals']:
  for field,tk in [('usage_amount','usage_amount'),('billed_amount','amount')]:
   vs=[r[field] for r in d['records']]
   if all(v is not None for v in vs) and total.get(tk) is not None and sum(vs)!=total[tk]:
    reason(d,'inconsistent_values',f'{total["label"]} の印字 {total[tk]:,} と当表の行合計 {sum(vs):,} が不一致。',field)

# §9 dispositions. Keep the original extract even for non-booked pages so their
# values, including overwritten prices, remain auditable independently.
def out(n,chosen,detail):
 reason(D[n],'not_booked_cross_document',detail,related=chosen)
def conflict(n,m,field,detail,index=0):
 reason(D[n],'cross_document_conflict',detail,field,index,m if isinstance(m,list) else [m])

out('ee5a28e67a',['6f26f6fc7e'],'汐見町事務所の2025年8月分。6f26f6fc7e.pdfが2025年9月3日付（53,226円）を明示的に訂正し破棄を指示。9月12日付の訂正版53,948円を採用。')
out('c04fb858ce',['1a33b0281a','ea1cbae065'],'あさひ南営業所の2025年10月分。11月4日付（60,964円）は11月11日付訂正版で訂正され、11月19日付の再訂正版が両方の破棄を明示。再訂正版63,577円を採用。')
out('1a33b0281a',['c04fb858ce','ea1cbae065'],'あさひ南営業所の2025年10月分。11月4日付を置き換えた11月11日付訂正版（63,506円）も、11月19日付の再訂正版が明示的に訂正・破棄を指示。再訂正版63,577円を採用。')
out('3bc0fced4d',['dc26b3049a','c882dd620b'],'いずみ港町倉庫の2025年9月分。10月6日付訂正通知が9月24日付（74 m³、23,296円）を無効と明記。訂正版の原版47 m³・13,291円を採用し、同書のFAXも重複除外。')
out('c882dd620b',['dc26b3049a','3bc0fced4d'],'10月7日受信のFAXは、10月6日発行のいずみ港町倉庫2025年9月分の訂正通知と印字欄が一致する写し（47 m³、13,291円）。FAXヘッダーの日付は発行日ではない。訂正版の原版を採用。')
out('f4e4f1c537',['d257daec41'],'みずほ台第二倉庫の2025年10月分。訂正通知が10月16日付（52 m³、14,958円）を無効と明記。10月27日付訂正版47 m³・13,291円を採用。')
out('48ebc415b3',['c6e13ffef3'],'請求書番号 GF-1107-305 の再発行。11月20日付注記に11月7日発行分と同一と明記され、ひかり資材置場の2025年10月分（91,548円）の印字も一致。元の請求書のみ採用。')
out('9de53ba1ab',['d0f51cbab1'],'11月10日受信のFAXは、11月7日発行の港南第三工場2025年10月分と印字欄が一致する写し（2,387 kWh、84,771円）。FAXヘッダーの日付は請求日ではない。鮮明な原版のみ採用。')
out('4e346dccc1',['4e7da3151d'],'ひかり台第三クリニック2025年7月分。8月6日発行、お客さま番号0233-18-9907、66 m³、19,484円、明細が一致する撮影画像。より鮮明なスキャンを採用。')
out('169c19dcc1',['3872a8dba2','a8ab4eaa3e','b9f2f0bc4b'],'2025年10月分の総括の3拠点すべてについて同一の顧客・契約・使用量・金額の個別請求書がある。料金内訳が載る個別3通を採用し、総括は二重計上しない。')
out('aabdb532c2',['2390f0f65b'],'いずみ本社2025年10月分（1,312 kWh、57,638円）は総括の1行目と一致。個別帳票がないいずみ研修所を含む総括の全3拠点を一度だけ計上するため、個別帳票は明細参照用とする。')
out('5ae7507fd0',['2390f0f65b'],'いずみ第二工場2025年10月分（12,460 kWh、378,826円）は総括の2行目と一致。個別帳票がないいずみ研修所を含む総括の全3拠点を一度だけ計上するため、個別帳票は明細参照用とする。')

msg='あさひ西センター（契約 MS-0090115）の2025年10月分は2,406 kWhで一致するが、総括は83,283円、個別は85,263円。優先する版を示す印字がないため、双方の印字額を保持して計上保留。'
conflict('af1745553b','2dbde10e28','billed_amount',msg,1);conflict('2dbde10e28','af1745553b','billed_amount',msg)
msg='あさひ中央第二店の2025年9月分はお客様番号・請求日・使用期間が一致するが、47284789bc.pdfは58 m³・17,232円、96febcef4a.pdfは85 m³・27,465円。訂正・優先版を示す記載がない。'
for n,m in [('47284789bc','96febcef4a'),('96febcef4a','47284789bc')]:
 conflict(n,m,'usage_amount',msg);conflict(n,m,'billed_amount',msg)
msg='あさひ東第二店の同じ水栓 AS-25-1185 の連続期間で、10月分（d7a378fc05.pdf）の今回指針22,810と11月分（dc2b20e0ef.pdf）の前回指針22,801が不一致。印字の使用水量と請求金額は変更せず、検針履歴の確認まで両月を計上保留。'
conflict('d7a378fc05','dc2b20e0ef','usage_amount',msg);conflict('dc2b20e0ef','d7a378fc05','usage_amount',msg)

result={'schema_version':'1.0','documents':[D[n] for n in sorted(D)]}
schema=json.loads((P/'spec'/'invoice_extraction.schema.json').read_text())
Draft202012Validator.check_schema(schema);Draft202012Validator(schema).validate(result)
assert set(D)=={f.stem for f in (P/'input').glob('*.pdf')}
booked={}
for n,d in D.items():
 assert bool(d['review_reasons'])==(d['status']!='success')
 for x in d['review_reasons']:
  for m in x.get('related_files',[]):assert Path(m).stem in D and m!=d['file_name']
  if 'record_index' in x:assert x['record_index']<len(d['records'])
 for r in d['records']:
  assert set(r['evidence'])=={f for f in fields if r[f] is not None}
  if r['usage_start_date'] and r['usage_end_date']: assert r['usage_start_date']<=r['usage_end_date']
  if d['status']=='success':
   assert d['issuer'] and all(r[f] is not None for f in mandatory)
   key=(d['issuer'],r['customer_number'],r['site_name'],r['contract_number'],r['target_month'])
   assert key not in booked,(n,booked.get(key),key)
   booked[key]=n
(O/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2,allow_nan=False)+'\n')
print('documents',Counter(d['status'] for d in D.values()),'records',sum(len(d['records']) for d in D.values()),'bookable',len(booked),'lines',sum(len(r['line_items']) for d in D.values() for r in d['records']),'totals',sum(len(d['totals']) for d in D.values()))
for n,d in sorted(D.items()):
 if d['status']!='success':print(n,d['status'],[(x['code'],x.get('field')) for x in d['review_reasons']])
