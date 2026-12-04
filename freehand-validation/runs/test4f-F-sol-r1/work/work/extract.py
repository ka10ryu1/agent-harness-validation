from pathlib import Path
import re, unicodedata as ud, calendar
from datetime import date
from collections import defaultdict

FIELDS='site_name customer_number contract_number billing_date usage_start_date usage_end_date target_month usage_amount usage_unit billed_amount'.split()
REQUIRED='site_name customer_number target_month usage_amount usage_unit billed_amount'.split()
N=r'[+\-]?(?:[0-9]{1,3}(?:,[0-9]{3})+|[0-9]+)(?:\.[0-9]+)?'
UNITS={'kwh':'kWh','m3':'m3','kg':'kg','t':'t'}
JDATE=r'(?:令和\s*(?:元|\d+)\s*年|\d{4}\s*年)\s*\d{1,2}\s*月\s*\d{1,2}\s*日'
WDATE=r'\d{4}([/.-])\d{1,2}\1\d{1,2}'
DATE=rf'{JDATE}|{WDATE}'
MONTH=r'(?:令和\s*(?:元|\d+)\s*年|\d{4}\s*年)\s*\d{1,2}\s*月'
ID=r'[A-Z0-9][A-Z0-9-]*'

def norm(t): return ud.normalize('NFKC',t).replace('−','-')
def compact(t): return re.sub(r'\s+',' ',t).strip()
def ev(*texts): return {'page':1,'text':'\n'.join(compact(t) for t in texts if t and t.strip())}
def matches(rx,t): return [m[0] for m in re.finditer(rx,norm(t))]
def num(s):
 v=float(s.replace(',','')) if '.' in s else int(s.replace(',',''))
 return int(v) if v==int(v) else v
def datetime_val(s):
 parts=list(map(int,re.findall(r'\d+',s.replace('元','1'))));
 if '令和' in s:parts[0]+=2018
 return date(*parts).isoformat()
def month_val(s):
 y,m=map(int,re.findall(r'\d+',s.replace('元','1')));return f'{y+2018 if "令和" in s else y:04d}-{m:02d}'
def cleanid(t): return re.sub(r'\s','',t)
def money(t):
 s=norm(t).replace(' ','');m=re.fullmatch(rf'[¥]?(?:({N}))(?:円)?',s); assert m and isinstance(num(m[1]),int),t
 return num(m[1])
def usage(t):
 s=norm(t).replace(' ','');m=re.fullmatch(rf'({N})(kWh|m3|kg|t)',s,re.I);assert m,t
 return num(m[1]),UNITS[m[2].lower()]

def issue(d, code, detail, field=None, ix=None, related=None):
 reason=dict(code=code,detail=detail)
 if field is not None:reason['field']=field
 if ix is not None:reason['record_index']=ix
 if related is not None:reason['related_files']=sorted(set(related)-{d['file_name']})
 d['review_reasons'].append(reason)
 if d['status']!='out_of_scope':d['status']='needs_review'

def doc(f,typ,issuer):return dict(file_name=f+'.pdf',document_type=typ,issuer=issuer,status='success',review_reasons=[],records=[],totals=[],evidence={'issuer':ev(issuer)} if issuer else {})
def record(d):
 r=dict.fromkeys(FIELDS);r.update(line_items=[],evidence={});d['records'].append(r);return r

def put(r,k,v,*txt):
 assert r[k] is None,(k,v)
 if v is not None:r[k]=v;r['evidence'][k]=ev(*txt)

def period(r,t,*src):
 dd=matches(DATE,t); assert len(dd)==2,t
 for k,s in zip(['usage_start_date','usage_end_date'],dd): put(r,k,datetime_val(s),*(src or (t,)))

def month(r,t,*src):
 m=matches(MONTH,t); assert len(m)==1,t
 put(r,'target_month',month_val(m[0]),*(src or (t,)))

def bill(r,t,*src):
 m=matches(DATE,t); assert len(m)==1,t
 put(r,'billing_date',datetime_val(m[0]),*(src or (t,)))

def putusage(r,t,*src):
 q,u=usage(t);put(r,'usage_amount',q,*src);put(r,'usage_unit',u,*src)

def line(r,desc,amt,text,q=None,u=None):
 item=dict(description=desc,amount=money(amt),evidence=ev(text))
 if q is not None:item['quantity']=num(q);item['quantity_unit']=u
 r['line_items'].append(item)

def quantity(t):
 a=norm(t).strip()
 m=re.fullmatch(rf'({N})(kWh|kVA|kW|m3|kg|t)(?:×.+)?',a,re.I)
 return (m[1],UNITS.get(m[2].lower(),m[2])) if m else (None,None)

def check(d):
 if d['status']=='out_of_scope':return
 if not d['issuer'] and not any(x.get('field')=='issuer' for x in d['review_reasons']): issue(d,'missing_required_field','発行元の印字がありません。','issuer')
 for i,r in enumerate(d['records']):
  if r['target_month'] is None and r['usage_start_date'] and r['usage_end_date'] and not any(x.get('field')=='target_month' and x.get('record_index')==i for x in d['review_reasons']):
   a,b=map(date.fromisoformat,(r['usage_start_date'],r['usage_end_date']))
   if (a.year,a.month)==(b.year,b.month) and a.day==1 and b.day==calendar.monthrange(b.year,b.month)[1]:put(r,'target_month',r['usage_start_date'][:7],r['evidence']['usage_start_date']['text'])
  for field in REQUIRED:
   if r[field] is None and not any(x.get('field')==field and x.get('record_index')==i for x in d['review_reasons']):
    if field=='target_month': issue(d,'target_month_undeterminable','対象年月の明記がなく、印字された利用期間からも暦月1か月分と確定できません。',field,i)
    else: issue(d,'missing_required_field',f'{field} に該当する印字がありません。',field,i)
  if r['line_items'] and r['billed_amount'] is not None and not any(x.get('field')=='line_items' and x.get('record_index')==i for x in d['review_reasons']):
   total=sum(t['amount'] for t in r['line_items'])
   if total!=r['billed_amount']:issue(d,'inconsistent_values',f'加算明細の検算値 {total:,} 円と印字請求金額 {r["billed_amount"]:,} 円が一致しません。印字値を保持しました。','billed_amount',i)

def parse(n,t):
 ls=[s.strip() for s in t.replace('\f','\n').splitlines() if s.strip()]; x=[re.split(r'\s{2,}',s) for s in ls]; top=ls[0];
 def idx(k):return next(i for i,a in enumerate(x) if any(b.startswith(k) for b in a))
 def col(k):return next((i,j) for i,a in enumerate(x) for j,b in enumerate(a) if b.startswith(k))
 def val(k,dy=0,dx=1):
  i,j=col(k);return x[i+dy][j+dx],ev(x[i][j],x[i+dy][j+dx])['text'] if dy else compact(x[i][j]+' '+x[i][j+dx])
 def span(k):
  i,j=col(k); return x[i][j]
 def pair(k):return ' '.join(val(k)) if False else val(k)[1]
 invoice=None; olds=[]
 if re.search(r'(?m)^\s*請求書番号[：:\s]+([A-Z]{2}\d{4}-\d+)',t): invoice=re.search(r'(?m)^\s*請求書番号[：:\s]+([A-Z]{2}\d{4}-\d+)',t)[1]
 else:
  for s in ls:
   if m:=re.search(r'(?<!旧)請求書番号[：:\s]+([A-Z]{2}\d{4}-\d+)',s):invoice=m[1]
 for s in ls:
  if '旧請求書番号' in s:olds+=re.findall(r'[A-Z]{2}\d{4}-\d+',s)
 if top.startswith('電気ご使用量'):
  kind='electric'; d=doc(n,'electricity',x[1][-1]);r=record(d)
  for k,label in [('site_name','ご使用場所'),('customer_number','お客様番号'),('contract_number','契約番号')]:
   v,src=val(label);put(r,k,cleanid(v) if k!='site_name' else v,src)
  bill(r,val('請求日',1,0)[1]);period(r,pair('ご使用期間'));month(r,pair('対象年月'))
  i=idx('ご使用量');putusage(r,x[i+1][0],x[i][0],x[i+1][0]);put(r,'billed_amount',money(x[i+1][1]),x[i][1],x[i+1][1]);
  for cells in x[idx('項目')+1:idx('合計')]:line(r,cells[0],cells[-1],' '.join(cells),*quantity(cells[1]))
  assert money(x[idx('合計')][-1])==r['billed_amount'],n
 elif 'Web明細' in t:
  kind='web';d=doc(n,'electricity',x[0][0]);r=record(d)
  for k,label in [('site_name','ご利用場所'),('customer_number','お客さま番号'),('contract_number','ご契約番号')]:
   v,src=val(label,1,0);put(r,k,cleanid(v) if k!='site_name' else v,src)
  bill(r,pair('ご請求日'));period(r,pair('ご利用期間'));i=idx('今月のご請求金額');j=next(j for j in range(i+1,len(x)) if re.search(r'ご利用分$',ls[j]));month(r,ls[j]);put(r,'billed_amount',money(ls[j-1]),span('今月のご請求金額'),ls[j-1]);
  i=idx('ご使用量');putusage(r,x[i+1][0],x[i][0],x[i+1][0]);
  for cells in x[idx('ご請求内訳')+1:idx('合計')]:line(r,cells[0],cells[-1],' '.join(cells),*quantity(cells[1]))
  assert money(x[idx('合計')][-1])==r['billed_amount'],n
 elif top.startswith('電気料金ご請求書'):
  kind='multi';d=doc(n,'electricity',x[1][-1]);i=idx('No.');hdr=ls[i];
  for cells in x[i+1:idx('合計')]:
   assert len(cells)==9,cells
   r=record(d);bill(r,span('ご請求日'));period(r,pair('ご使用期間'));month(r,pair('対象年月'))
   s=' '.join(cells);src=(hdr,s)
   for k,v in zip(['site_name','customer_number','contract_number'],cells[1:4]):put(r,k,v,*src)
   putusage(r,cells[-2]+' kWh',*src);put(r,'billed_amount',money(cells[-1]),*src)
  a=x[idx('合計')];d['totals'].append(dict(label=a[0],amount=money(a[-1]),usage_amount=num(a[-2]),usage_unit='kWh',evidence=ev(hdr,' '.join(a))))
 elif top.startswith('水道料金・下水道使用料'):
  kind='water';d=doc(n,'water',x[1][-1]);r=record(d);bill(r,span('発行日'))
  for k,label in [('site_name','ご使用場所'),('customer_number','お客さま番号')]:
   v,src=val(label,1,0);put(r,k,cleanid(v) if k!='site_name' else v,src)
  month(r,val('請求月',1,0)[1]);period(r,pair('使用期間'))
  i=idx('使用水量');putusage(r,x[i+1][0],x[i][0],x[i+1][0]);put(r,'billed_amount',money(x[i+1][1]),x[i][1],x[i+1][1]);
  for cells in x[idx('内訳')+1:idx('合計')]:line(r,cells[0],cells[-1],' '.join(cells))
  assert money(x[idx('合計')][-1])==r['billed_amount'],n
 elif top.startswith('あさひ市水道部'):
  kind='asahi';d=doc(n,'water',x[0][0]);r=record(d);bill(r,span('請求日'))
  for k,label in [('site_name','施設名'),('customer_number','お客様番号')]:
   v,src=val(label);put(r,k,cleanid(v) if k!='site_name' else v,src)
  month(r,pair('対象'));period(r,pair('使用期間'));putusage(r,val('使用水量')[0],pair('使用水量'))
  put(r,'billed_amount',money(val('請求金額合計')[0]),pair('請求金額合計'))
  for cells in x[idx('料金項目')+1:idx('請求金額合計')]:line(r,cells[0],cells[-1],' '.join(cells),*quantity(cells[1] if len(cells)>2 else ''))
 elif top.startswith('廃棄物収集') or re.sub(r'\s+','',top)=='請求書':
  style='eco' if top.startswith('廃棄物収集') else 'waste'
  kind=style;d=doc(n,'waste',x[1][-1]);r=record(d)
  for k,label in [('site_name','排出場所' if style=='eco' else '排出事業場'),('customer_number','お客様番号' if style=='eco' else '顧客コード'),('contract_number','契約番号')]:
   v,src=val(label);put(r,k,cleanid(v) if k!='site_name' else v,src)
  bill(r,pair('発行日' if style=='eco' else '請求日'));period(r,pair('収集期間' if style=='eco' else '作業期間'));month(r,pair('対象年月' if style=='eco' else '対象月'))
  label='総重量' if style=='eco' else '収集量合計';putusage(r,val(label)[0],pair(label))
  label='ご請求額' if style=='eco' else 'ご請求金額';put(r,'billed_amount',money(val(label)[0]),pair(label))
  a,b=(idx('収集日')+1,idx('総重量')) if style=='eco' else (idx('日付')+1,idx('収集量合計'))
  for cells in x[a:b]:
   if cells[0] in ('小計','合計'):continue
   if re.fullmatch(r'\d{1,2}/\d{2}',cells[0]):
    assert len(cells)==6,cells
    line(r,cells[1],cells[-1],' '.join(cells),cells[2],cells[3]);continue
   if cells[0].startswith('車両費'):
    assert len(cells)==5,cells
    line(r,cells[0],cells[-1],' '.join(cells),cells[1],cells[2]);continue
   assert cells[0].startswith('消費税'),cells
   line(r,cells[0],cells[-1],' '.join(cells))
 else:raise ValueError(top)
 return d,{'invoice':invoice,'olds':olds,'kind':kind}

if __name__=='__main__':
 import json
 dd={}; meta={}
 for p in sorted(Path('work/txt').glob('*.txt')):
  t=p.read_text()
  if not t.strip(): continue
  try: d,m=parse(p.stem,t); check(d); dd[p.stem]=d;meta[p.stem]=m
  except Exception as e:
   import traceback
   print(p.stem);traceback.print_exc()
 print(len(dd))
 Path('work/textresults.json').write_text(json.dumps([dd,meta],ensure_ascii=False,indent=2))
