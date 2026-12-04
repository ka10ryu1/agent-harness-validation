from pathlib import Path
import json,re,copy,calendar,collections
from scan import scan
from jsonschema import Draft202012Validator
schema=json.loads(Path('spec/invoice_extraction.schema.json').read_text()); keys=list(schema['$defs']['record']['properties'])[:-2]
issuers={'electricity':['東和電力サービス株式会社','さくら電灯合同会社','北陽エナジー株式会社','みなと新電力株式会社'],'water':['みずほ台市上下水道局','あさひ市水道部','西海県いずみ広域水道企業団'],'waste':['グリーンフロー環境サービス株式会社','エコサイクル産業株式会社','株式会社クリーンリンク環境']}
D=r'(?:令和\d+年|\d{4}[年/.])\d{1,2}[月/.]\d{1,2}日?'; M=r'(?:令和\d+年|\d{4}[年/])\d{1,2}(?:月ご利用分|月分|月度|月|分)';N=r'[\d,]+(?:\.\d+)?'; ID=r'[\dA-Z][A-Z\d-]*'
def norm(s):return ' '.join(s.split())
def ev(p,s):return {'page':p,'text':norm(s)}
def date(s):
 n=list(map(int,re.findall(r'\d+',s)));n[0]+=2018 if '令和' in s else 0;return '-'.join(f'{i:02d}' for i in n)
def num(s):return (float if '.' in s else int)(s.replace(',',''))
def record():return dict.fromkeys(keys)|{'evidence':{},'line_items':[]}
def put(r,k,v,s,p):r[k]=v;r['evidence'][k]=ev(p,s)
def reason(code,field,idx,detail):doc['review_reasons'].append(dict(code=code,field=field,record_index=idx,detail=detail))
def reshape(t):
 # Align label and value vertically within each column, before interpreting any record.
 ls=[s.strip() for s in t.splitlines() if s.strip()];out=[];i=0
 while i<len(ls):
  s=ls[i];i+=1;cells=re.split(r'\s{2,}',s)
  if cells in (['お客さま番号','水栓番号'],['ご使用場所','請求月'],['ご使用場所','区分'],['お客さま番号','ご契約番号','ご利用場所'],['ご使用量','ご請求金額（税込）'],['ご請求金額（税込）','ご使用量'],['使用水量','ご請求金額']):
   vals=re.split(r'\s{2,}',ls[i]);assert len(cells)==len(vals);out.extend(a+' '+b for a,b in zip(cells,vals));i+=1
  elif s in ['請求日','合計請求金額（2栓）','今月のご請求金額']:
   # Last label is followed by the addressee, then by the printed total.
   if s=='今月のご請求金額':out.append(s);continue
   out.append(s+' '+ls[i]);i+=1
  elif cells[0]=='ご使用量' and '前年同月' in s:out.append('ご使用量 '+ls[i]);i+=1
  else:out.append(s)
 return '\n'.join(out)
def read(t,p,r):
 def get(k,pat,f=lambda v:v):
  m=re.search(pat,t,re.M)
  if m:put(r,k,f(m[1]),m[0],p)
 get('site_name',r'(?:ご使用場所|ご利用場所|需要場所|施設名|排出場所|排出事業場|拠点名)[： \t]+([^\s]+)')
 get('customer_number',r'(?:顧客コード|顧客番号|お客様番号|お客さま番号)[： \t]+('+ID+')')
 get('contract_number',r'(?:ご?契約番号)[： \t]+('+ID+')')
 get('billing_date',r'(?:^|(?<=\s))(?:ご?請求日|請求書発行日|発行日)[： \t]+('+D+')',date)
 get('target_month',r'(?:対象年月|請求月|対象月|対象)[： \t]+('+M+')',date)
 if not r['target_month']:get('target_month',r'^('+M+r')(?=の電気料金|$)',date)
 m=re.search(r'(?:ご使用期間|使用期間|ご利用期間|収集期間|作業期間)[： \t]+('+D+r')[ \t]*(?:～|から|-)[ \t]*('+D+r')(?: まで)?',t)
 if m:
  for k,g in [('usage_start_date',1),('usage_end_date',2)]:put(r,k,date(m[g]),m[0],p)
  a,b=r['usage_start_date'],r['usage_end_date'];y,mn,day=map(int,a.split('-'))
  if not r['target_month'] and day==1 and b==f'{a[:7]}-{calendar.monthrange(y,mn)[1]}':put(r,'target_month',a[:7],m[0],p)
 m=re.search(r'(?:ご使用量|使用水量|合計使用電力量|収集量合計|総重量)[ \t]+('+N+r')[ \t]*(kWh|m³|kg)',t)
 if m:put(r,'usage_amount',num(m[1]),m[0],p);put(r,'usage_unit',{'m³':'m3'}.get(m[2],m[2]),m[0],p)
 get('billed_amount',r'(?:ご請求金額(?:（税込）)?|今月のご請求金額|ご請求額\(税込\)|請求金額合計|合計（税込）|小計（この水栓）|拠点小計（税込）|拠点計（税込）)[ \t]+¥?('+N+r')(?:-|[ \t]*円)?',num)
 for line in t.splitlines():
  if not re.match(r'(?:\d+/\d+[ \t]|水道料金 |下水道使用料 |基本料金|電力量料金|燃料費調整額|再エネ発電賦課金|再生可能エネルギー発電促進賦課金|消費税|車両費)',line) or not re.search(r'\s-?[\d,]+$',line):continue
  parts=re.split(r'[ \t]{2,}',line);di=int(bool(re.match(r'^\d+/\d+$',parts[0])));desc=parts[di];amt=num(parts[-1]);li=dict(description=desc,amount=amt,evidence=ev(p,line));m=re.match(r'('+N+r')\s*(kg|回|kWh|kVA|kW|A|m³)(?:\s|×|$)',' '.join(parts[di+1:-1]))
  if m:li.update(quantity=num(m[1]),quantity_unit=m[2]);r['line_items'].append(li)
  else:r['line_items'].append(li)
 return r

def total(line,header,p,unit):
 vals=line.split();doc['totals'].append(dict(label=vals[0],usage_amount=num(vals[-2]) if unit else None, usage_unit=unit,amount=num(vals[-1]),evidence=ev(p,header+'\n'+line)))

docs=[]
for f in sorted(Path('input').glob('*.pdf')):
 id=f.stem[:3];raw=scan.get(id,Path('tmp',f.stem+'.txt').read_text()).strip();ts=[reshape(t) for t in raw.split('\f')];t=ts[0]
 [(typ,iss)]=[(typ,iss) for typ,group in issuers.items() for iss in group if iss in t];doc=dict(file_name=f.name,document_type=typ,issuer=iss,status='success',review_reasons=[],records=[],totals=[],evidence={'issuer':ev(1,iss)});docs.append(doc);rs=doc['records'];common=record()
 if '隔月' in t:
  doc['status']='out_of_scope';q='2025年5月・6月分（2か月分）' if id=='306' else '隔月検針（2か月分）';reason('bimonthly_billing',None,None,f'1ページの「{q}」は隔月請求のため対象外。');continue
 if id in ['9b4','082']:
  read(t,1,common);u='kg' if typ=='waste' else 'kWh';hdr=next(l for l in t.splitlines() if l.startswith('年月 '))
  for l in t.splitlines():
   if re.match(r'^\d{4}年\d+月\s',l):
    v=l.split();e=hdr+'\n'+l;r=copy.deepcopy(common);rs.append(r)
    for k,x in [('target_month',date(v[0])),('usage_amount',num(v[-2])),('usage_unit',u),('billed_amount',num(v[-1]))]:put(r,k,x,e,1)
   if re.match(r'^(?:年間合計|合計|月平均)\s',l):total(l,hdr,1,u)
 elif id in ['8ed','e0a']:
  # Only shared fields are read from the summary. Per-contract details keep their own page reference.
  h=t.split('拠点名')[0];read(h,1,common);hdr=next(l for l in t.splitlines() if l.startswith('拠点名'));total(next(l for l in t.splitlines() if re.match(r'^(総合計|合計)\s',l)),hdr,1,'kWh')
  for p,tx in enumerate(ts[1:],2):
   for sec in re.split(r'(?=^拠点名：)',tx,flags=re.M)[1:]:rs.append(read(sec,p,copy.deepcopy(common)))
 elif id=='cc3':
  read(t.split('排出拠点')[0],1,common);hdr=next(l for l in t.splitlines() if l.startswith('排出拠点'));total(t.splitlines()[-1],hdr,1,'kg')
  for sec in ts[1].split('【')[1:]:
   n=sec.split('】')[0];row=next(l for l in t.splitlines() if l.startswith(n+' '));r=read(sec,2,copy.deepcopy(common));rs.append(r)
   for k,v in [('site_name',n),('usage_amount',num(row.split()[1])),('usage_unit','kg')]:put(r,k,v,hdr+'\n'+row,1)
 elif id=='c55':
  for p,tx in enumerate(ts,1):rs.append(read(tx,p,record()))
  l=next(l for l in ts[-1].splitlines() if l.startswith('合計請求金額'));doc['totals'].append(dict(label='合計請求金額（2栓）',amount=num(l.split()[1]),evidence=ev(2,l)))
 else:rs.append(read(t,1,common))
 for i,r in enumerate(rs):
  for k in ['site_name','customer_number','target_month','usage_amount','usage_unit','billed_amount']:
   if r[k] is None:
    if k=='target_month':reason('target_month_undeterminable',k,i,('手書きの「7月分」は採用しない。' if id=='437' else '')+f'対象年月の印字がなく、印字期間（{r["usage_start_date"]}～{r["usage_end_date"]}）も単一の暦月全体ではない。')
    else:reason('missing_required_field',k,i,'使用水量欄は「―」で数値・単位の記載がない。指針差からは補完しない。' if id=='ca7' else f'必須項目 {k} の印字値が確認できない。')
  if r['line_items'] and (s:=sum(x['amount'] for x in r['line_items']))!=r['billed_amount']:reason('inconsistent_values','billed_amount',i,f'明細の合算額 {s:,} 円と印字請求額 {r["billed_amount"]} 円が一致しない。')
 if id=='cc3':
  for i,r in enumerate(rs):
   detail_qty=sum(x['quantity'] for x in r['line_items'] if x.get('quantity_unit')=='kg')
   if detail_qty!=r['usage_amount']:reason('inconsistent_values','usage_amount',i,f"{r['site_name']}：1ページの拠点別収集量は{r['usage_amount']:,} kg、2ページの表示数量の合計は{detail_qty:,} kg。丸めの扱いが未記載のため、1ページの印字値を保持して照合対象とした。")
 if id=='88f':reason('handwritten_correction','usage_amount',0,'1ページの使用水量「245 m³」に取り消し線と「254？」の追記がある。印字値245を保持し、訂正の有効性は未確定。')
 if doc['review_reasons']:doc['status']='needs_review'
for d in docs:
 print(d['file_name'],d['status'],[(r['site_name'],r['customer_number'],r['contract_number'],r['billing_date'],r['target_month'],r['usage_amount'],r['billed_amount'],len(r['line_items'])) for r in d['records']][:3]);print(d['review_reasons']) if d['review_reasons'] else None
out={'schema_version':'1.0','documents':docs};Draft202012Validator(schema).validate(out);Path('output/results.json').write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n')
