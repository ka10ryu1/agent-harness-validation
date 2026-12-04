from pathlib import Path
import json,re,subprocess
from jsonschema import Draft202012Validator
file,=Path('input').glob('*.pdf')
raw=subprocess.check_output(['pdftotext','-layout',file,'-']).decode()
pages=['\n'.join(' '.join(l.split()) for l in p.splitlines() if l.strip()) for p in raw.split('\f') if p.strip()]
def ev(n,text):return dict(page=n,text=text)
def num(s):return int(s.replace(',',''))
def date(s):return '%04d-%02d-%02d'%tuple(map(int,re.findall(r'\d+',s)))
def match(pat,s):return re.search(pat,s)[0]
s=pages[0];issuer=match(r'さくら電灯合同会社',s)
d=dict(file_name=file.name,document_type='electricity',issuer=issuer,status='success',review_reasons=[],records=[],totals=[],evidence={'issuer':ev(1,issuer)})
for n,page in enumerate(pages[1:],2):
 for block in page.split('拠点名：')[1:]:
  block='拠点名：'+block
  r={'line_items':[],'evidence':{}};d['records'].append(r)
  def put(k,v,text,pg=n):r[k]=v;r['evidence'][k]=ev(pg,text)
  for k,pattern in [('site_name',r'拠点名：(\S+)'),('contract_number',r'契約番号：(\S+)')]:
   m=re.search(pattern,block);put(k,m[1],m[0])
  for k,pattern,fn in [('billing_date',r'ご請求日 (\S+)',date),('customer_number',r'お客様番号 (\d+)',str),('target_month',r'対象年月 (\d+年\d+月分)',lambda v:'%04d-%02d'%tuple(map(int,re.findall(r'\d+',v))))]:
   m=re.search(pattern,s);put(k,fn(m[1]),m[0],1)
  m=re.search(r'ご使用期間 (\S+)～(\S+)',block)
  for i,k in enumerate(['usage_start_date','usage_end_date'],1):put(k,date(m[i]),m[0])
  m=re.search(r'ご使用量 ([\d,]+) (kWh)',block);put('usage_amount',num(m[1]),m[0]);put('usage_unit',m[2],m[0])
  m=re.search(r'拠点小計（税込） ([\d,]+)',block);put('billed_amount',num(m[1]),m[0])
  for l in block.split('金額（円）\n')[1].split('拠点小計（税込）')[0].splitlines():
   desc,rate,amt=l.split();item=dict(description=desc,amount=num(amt),evidence=ev(n,l));q=re.match(r'([\d,]+)(kWh|kVA|kW)',rate)
   if q:item.update(quantity=num(q[1]),quantity_unit=q[2])
   r['line_items'].append(item)
  assert sum(x['amount'] for x in r['line_items'])==r['billed_amount']
  assert re.search(fr"^{r['site_name']} {r['contract_number']} \S+ {r['usage_amount']:,} {r['billed_amount']:,}$",s,re.M)
m=re.search(r'^(総合計) ([\d,]+) ([\d,]+)$',s,re.M);header=match(r'拠点名 契約番号 契約種別 使用量\(kWh\) 請求金額\(円\)',s)
t=dict(label=m[1],amount=num(m[3]),usage_amount=num(m[2]),usage_unit='kWh',evidence=ev(1,header+'\n'+m[0]));d['totals'].append(t)
assert t['amount']==sum(r['billed_amount'] for r in d['records']) and t['usage_amount']==sum(r['usage_amount'] for r in d['records'])
result=dict(schema_version='1.0',documents=[d]);Draft202012Validator(json.loads(Path('spec/invoice_extraction.schema.json').read_text())).validate(result)
for e in [d['evidence']['issuer'], *[v for r in d['records'] for v in r['evidence'].values()], *[i['evidence'] for r in d['records'] for i in r['line_items']],t['evidence']]:
 assert all(l in pages[e['page']-1] for l in e['text'].splitlines())
Path('output/results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
