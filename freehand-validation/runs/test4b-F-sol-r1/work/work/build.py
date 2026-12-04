from pathlib import Path
from collections import Counter
import datetime as dt
import re, json
from copy import deepcopy
from jsonschema import Draft202012Validator
import fitz

DOCS={}
FIELDS='site_name customer_number contract_number billing_date usage_start_date usage_end_date target_month usage_amount usage_unit billed_amount'.split()
REQUIRED='site_name customer_number target_month usage_amount usage_unit billed_amount'.split()

def text(s): return re.sub(r'[ \t\u3000]+',' ',s.strip())
def ev(p,s): return dict(page=p,text='\n'.join(text(line) for line in s.strip().splitlines()))
def num(s):
 s=s.replace(',',''); return float(s) if '.' in s else int(s)
def billing_date(s):
 vals=list(map(int,re.findall(r'\d+',s))); assert len(vals)==3,s
 if '令和' in s: vals[0]+=2018
 return dt.date(*vals).isoformat()
def month(s):
 vals=list(map(int,re.findall(r'\d+',s))); assert len(vals)==2,s
 if '令和' in s: vals[0]+=2018
 return f'{vals[0]:04d}-{vals[1]:02d}'

def doc(f,typ,issuer, decision_source):
 d=dict(file_name=f+'.pdf',document_type=typ,issuer=issuer,review_reasons=[],records=[],totals=[],evidence={})
 if issuer: d['evidence']['issuer']=ev(1,issuer)
 DOCS[f]=d
 # Schema does not allow evidence.document_type; keep it for report only.
 TYPES[f]=decision_source
 return d
TYPES={}

def record(d):
 r=dict.fromkeys(FIELDS); r.update(line_items=[],evidence={}); d['records'].append(r); return r

def setv(r,key,val,p,s):
 assert key in FIELDS and val is not None and s
 r[key]=val; r['evidence'][key]=ev(p,s)

def attrs(r,p,**fields):
 for key,f in fields.items():
  val,s=f if isinstance(f,tuple) else (f,f)
  if key=='billing_date': val=billing_date(val)
  elif key=='target_month': val=month(val)
  elif key in ('usage_amount','billed_amount') and isinstance(val,str): val=num(val)
  setv(r,key,val,p,s)

def period(r,p,a,b,s):
 setv(r,'usage_start_date',billing_date(a),p,s); setv(r,'usage_end_date',billing_date(b),p,s)

def usage(r,p,n,u,s): attrs(r,p,usage_amount=(n,s),usage_unit=(u,s))

def item(r,p,desc,n,s,q=None,u=None):
 l=dict(description=desc,amount=num(n) if isinstance(n,str) else n,evidence=ev(p,s))
 if q is not None: l.update(quantity=num(q) if isinstance(q,str) else q,quantity_unit=u)
 r['line_items'].append(l)

def money_rows(r,p,lines):
 for line in lines:
  fs=re.split(r'\s{2,}',line.strip()); assert len(fs) in {2,3}, fs
  mid=fs[1] if len(fs)==3 else ''
  m=re.fullmatch(r'([\d,.]+)\s*(kWh|kVA|m³|m3|A|kg|t|回)(?:×[\d.,+\-]+円)?',mid)
  item(r,p,fs[0],fs[-1],line,*(m.groups() if m else ()))

def total(d,p,l,n,s,q=None,u=None):
 d['totals'].append(dict(label=l,amount=num(n) if isinstance(n,str) else n,usage_amount=num(q) if isinstance(q,str) else q,usage_unit=u,evidence=ev(p,s)))

def reason(d,code,field,detail,i=None):
 d['review_reasons'].append(dict(code=code,field=field,record_index=i,detail=detail))

def pages(f): return Path(f'work/{f}.txt').read_text().split('\f')[:-1]
def ln(p,s): return next(z for z in p.splitlines() if s in z).strip()
def lns(p,s): return [z.strip() for z in p.splitlines() if s in z]
def span(p,a,b): return p.split(a,1)[1].split(b,1)[0]

def waste_rows(r,p,raw):
 for l in raw.splitlines():
  if m:=re.match(r'^\s*\d+/\d+\s+(.+?)\s+([\d,.]+)\s+(kg|t)\s+\S+\s+([\d,]+)\s*$',l):
   desc,q,u,n=m.groups(); item(r,p,desc,n,l,q,u)
  elif m:=re.match(r'^\s*(車両費[（(].+?[）)])\s+([\d,.]+)\s+(回)\s+\S+\s+([\d,]+)\s*$',l):
   desc,q,u,n=m.groups(); item(r,p,desc,n,l,q,u)
  elif m:=re.match(r'^\s*(消費税[（(].+?[）)])\s+.*?([\d,]+)\s*$',l):
   desc,n=m.groups(); item(r,p,desc,n,l)

def textual():
 f='07f6e86c00'; pp=pages(f); p=pp[0]
 d=doc(f,'waste','エコサイクル産業株式会社',(1,'一般廃棄物（不燃）収集運搬')); r=record(d)
 attrs(r,1,site_name=('いずみ食品第二工場','排出事業場 いずみ食品第二工場'),customer_number=('E-0120577','お客様番号 E-0120577'),contract_number=('EC-2025-077','契約番号 EC-2025-077'),billing_date=('2025年10月7日','請求日 2025年10月7日'),target_month=('2025年9月','対象月 2025年9月分'),billed_amount=('847,347',ln(p,'ご請求金額（税込）')))
 period(r,1,'2025年9月1日','2025年9月30日',ln(p,'収集期間')); usage(r,3,'17,391','kg',ln(pp[2],'収集量合計'))
 for i,p in enumerate(pp,1): waste_rows(r,i,p)

 f='10d8a6cdd0'; p=pages(f)[0]
 d=doc(f,'electricity','東和電力サービス株式会社',(1,'電気料金ご請求書（拠点別一覧）'))
 for l in p.splitlines():
  a=re.split(r'\s{2,}',l.strip())
  if not (len(a)==9 and a[0].isdigit()): continue
  ix,site,cust,contract,_,_,_,u,n=a
  r=record(d); s=ev(1,l)['text']
  attrs(r,1,site_name=(site,s),customer_number=(cust,s),contract_number=(contract,s),billed_amount=(n,s),target_month=('2025年10月','対象年月 2025年10月分'),billing_date=('2025年11月12日','ご請求日 2025年11月12日'))
  period(r,1,'2025年10月1日','2025年10月31日','ご使用期間 2025年10月1日～2025年10月31日（全拠点共通）')
  usage(r,1,u,'kWh','使用量(kWh)\n'+s)
 total(d,1,'合計','2,163,340','使用量(kWh) 請求金額(円)\n'+ln(p,'66,813'),'66,813','kWh')

 f='4c271772a5'; p=pages(f)[0]; d=doc(f,'waste','株式会社クリーンリンク環境',(1,'可燃ごみ 収集運搬・処分')); r=record(d)
 attrs(r,1,site_name=('あさひ第二倉庫',ln(p,'排出事業場')),customer_number=('C-000861','顧客コード C-000861'),contract_number=('WC-2025-0533','契約番号 WC-2025-0533'),billing_date=('2025/10/24','請求日 2025/10/24'),billed_amount=('93,619',ln(p,'ご請求金額（税込）')))
 period(r,1,'2025/09/16','2025/10/15',ln(p,'収集期間')); usage(r,1,'1,767.7','kg',ln(p,'収集量合計')); waste_rows(r,1,p)
 reason(d,'target_month_undeterminable','target_month','p.1：対象年月の印字欄がなく、収集期間 2025/09/16～2025/10/15 は月をまたぐ。',0)

 f='60411f1dc8'; p=pages(f)[0]; d=doc(f,'water','みずほ台市上下水道局',(1,'水道料金・下水道使用料のお知らせ（請求書）')); r=record(d)
 attrs(r,1,site_name=('みずほ台東倉庫','ご使用場所\nみずほ台東倉庫'),customer_number=('03-118-3307','お客さま番号\n03-118-3307'),target_month=('2025年12月','請求月\n2025年12月分'),billing_date=('2025年12月16日',ln(p,'発行日')),billed_amount=('17,232','ご請求金額\n17,232 円'))
 period(r,1,'2025年11月8日','2025年12月8日','使用期間 2025年11月8日～2025年12月8日'); usage(r,1,'58','m3','使用水量\n58 m³')
 money_rows(r,1,[l for l in p.splitlines() if l.startswith(('水道料金 ','下水道使用料 '))])

 f='7ac3389d81'; pp=pages(f); p=pp[0]; d=doc(f,'electricity','さくら電灯合同会社',(1,'電気料金ご請求書（総括表）')); by_contract={}
 for l in p.splitlines():
  a=re.split(r'\s{2,}',l.strip())
  if not (len(a)==5 and a[2].startswith('TW-')): continue
  site,cust,contract,u,n=a
  r=record(d); by_contract[contract]=r; s=ev(1,l)['text']
  attrs(r,1,site_name=(site,s),customer_number=(cust,s),contract_number=(contract,s),billed_amount=(n,s),billing_date=('令和7年12月10日',ln(p,'ご請求日')),target_month=('令和7年11月',ln(p,'対象年月')))
  usage(r,1,u,'kWh','使用量(kWh)\n'+s)
 total(d,1,'総合計','796,789','使用量(kWh) 請求金額(円)\n'+ln(p,'総合計'),'26,783','kWh')
 for i,p in enumerate(pp[1:],2):
  for block in p.split('ご使用場所：')[1:]:
   c=re.search(r'契約番号\s+(TW-\S+)',block).group(1); r=by_contract[c]
   st='令和7年10月29日'; en='令和7年11月27日'; s='ご使用期間 '+st+'～'+en
   period(r,i,st,en,s)
   money_rows(r,i,[l for l in block.splitlines() if l.startswith(('基本料金','電力量料金','燃料費調整額','再エネ発電賦課金','消費税等（10%）'))])

 f='a1991cedb1'; p=pages(f)[0]; d=doc(f,'water','西海県いずみ広域水道企業団',(1,'上下水道料金 請求書')); r=record(d)
 attrs(r,1,site_name=('いずみ南口店',ln(p,'施設名')),customer_number=('0211-52-0174',ln(p,'お客様番号')),billing_date=('2025年8月12日','請求日：2025年8月12日'),target_month=('2025年8月',ln(p,'対象')),billed_amount=('11,473',ln(p,'請求金額合計')))
 period(r,1,'2025年7月4日','2025年8月3日',ln(p,'使用期間')); usage(r,1,'41','m3',ln(p,'使用水量'))
 money_rows(r,1,[l for l in p.splitlines() if l.strip().startswith(('水道料金 ','下水道使用料 '))])

 f='aea9278426'; d=doc(f,'water','あさひ市水道部',(1,'水道料金・下水道使用料のお知らせ（2か月分）'))
 reason(d,'bimonthly_billing',None,'p.1：「区分 隔月検針（2か月分）」「※ 本市では、検針およびご請求を2か月ごとに行っています（隔月検針・隔月請求）。」')

 f='b2bd35dca3'; p=pages(f)[0]; d=doc(f,'electricity','東和電力サービス株式会社',(1,'電気ご使用量のお知らせ 兼 ご請求書')); r=record(d)
 attrs(r,1,site_name=('港北営業所','ご使用場所 港北営業所'),customer_number=('0012560981','お客様番号 0012560981'),contract_number=('K-2201-07720','契約番号 K-2201-07720'),billing_date=('2025年7月18日','請求日\n2025年7月18日'),target_month=('2025年7月','対象年月 2025年7月分'),billed_amount=('42,319','ご請求金額（税込）\n42,319 円'))
 period(r,1,'2025年6月12日','2025年7月11日','ご使用期間 2025年6月12日 ～ 2025年7月11日'); usage(r,1,'902','kWh','ご使用量\n902 kWh')
 money_rows(r,1,[l for l in p.splitlines() if l.startswith(('基本料金','電力量料金','燃料費調整額','再エネ発電賦課金'))])

if __name__=='__main__':
 textual()
 for f,d in DOCS.items(): print(f, len(d['records']),[(r['billed_amount'],sum(l['amount'] for l in r['line_items']),len(r['line_items'])) for r in d['records']])
