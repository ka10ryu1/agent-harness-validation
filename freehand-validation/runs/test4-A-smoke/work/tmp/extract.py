import re,json
from pathlib import Path
import fitz
from jsonschema import Draft202012Validator
from itertools import chain
root=Path('tmp'); out=Path('output'); docs=[]
def ev(t,p=1):return dict(page=p,text=t)
def doc(f,typ,iss):
 d=dict(file_name=f+'.pdf',document_type=typ,issuer=iss,status='success',review_reasons=[],records=[],totals=[],evidence={'issuer':ev(iss)});docs.append(d);return d
def record(d):
 r=dict.fromkeys('site_name customer_number contract_number billing_date usage_start_date usage_end_date target_month usage_amount usage_unit billed_amount'.split());r.update(line_items=[],evidence={});d['records'].append(r);return r
def put(r,k,v,text,p=1):r[k]=v;r['evidence'][k]=ev(text,p)
def use(r,n,u,txt,p=1):
 for k,v in [('usage_amount',n),('usage_unit',u)]:put(r,k,v,txt,p)
def date(s):
 m=re.fullmatch(r'(令和)?(\d+)年(\d+)月(?:(\d+)日|分)',s);e,y,a,b=m.groups();return f'{int(y)+(2018 if e else 0):04}-{int(a):02}'+(f'-{int(b):02}' if b else '')
def dates(r,k,h,s,p=1):put(r,k,date(s),h+' '+s,p)
def period(r,h,s,p=1):
 for k,v in zip(['usage_start_date','usage_end_date'],re.split(r'\s*[～〜]\s*',s)):put(r,k,date(v),h+' '+s,p)
def water(f,iss,site,cust,bh,bs,th,ts,per,n,a,lines):
 d=doc(f,'water',iss);r=record(d);put(r,'site_name',site,'ご使用場所 '+site);put(r,'customer_number',cust,'お客さま番号 '+cust);dates(r,'billing_date',bh,bs);dates(r,'target_month',th,ts);period(r,'使用期間',per);use(r,n,'m3',f'使用水量 {n} m³');put(r,'billed_amount',a,f'ご請求金額 {a:,} 円');
 for name,am in zip(['水道料金 基本料金','水道料金 従量料金','下水道使用料 基本使用料','下水道使用料 従量使用料'],lines):r['line_items'].append(dict(description=name,amount=am,evidence=ev(f'{name} {am:,}')))
 return d
water('3c89623501','西海県いずみ広域水道企業団','いずみ配送センター','0207-55-0913','請求日','2025年5月23日','対象月','2025年5月分','2025年4月15日～2025年5月14日',112,41848,[6100,19038,560,16150]);d=doc('7d73a57a70','water','あさひ市水道部');d.update(status='out_of_scope',review_reasons=[dict(code='bimonthly_billing',detail='1ページの区分に「隔月検針（2か月分）」と明記。月別に分割しない。')]);d=water('88f46d43ab','あさひ市水道部','あさひ第三工場','08-305-2218','発行日','令和7年6月20日','請求月','令和7年6月分','令和7年5月13日～令和7年6月11日',245,97155,[11000,46170,560,39425]);d.update(status='needs_review',review_reasons=[dict(code='handwritten_correction',field='usage_amount',record_index=0,detail='1ページの印字「245 m³」に取り消し線があり、手書きで「254?」「検針値要確認（254では？）」とある。印字値245を保持し、手書きの254は採用しない。')]);
def num(s):return int(s.replace(',',''))
def elines(r,segment,p):
 for name,basis,am in re.findall(r'^(基本料金|電力量料金(?:（第\d段階）)?|燃料費調整額|再エネ発電賦課金|消費税等（10%）)\s+([^\s]+)\s+(-?[\d,]+)\s*$',segment,re.M):
  v=dict(description=name,amount=num(am),evidence=ev(' '.join([name,basis,am]),p));q=re.match(r'([\d,]+)(kWh|kVA|kW)',basis)
  if q:v.update(quantity=num(q[1]),quantity_unit=q[2]);
  r['line_items'].append(v)
f='8ed9c136ee';d=doc(f,'electricity','さくら電灯合同会社');pages=(root/(f+'.txt')).read_text().split('\f');
for p,t in enumerate(pages[1:3],2):
 for seg in t.split('拠点名：')[1:]:
  r=record(d);site,contract=re.match(r'(\S+)\s+契約番号：(\S+)',seg).groups();put(r,'site_name',site,'拠点名：'+site,p);put(r,'contract_number',contract,'契約番号：'+contract,p);put(r,'customer_number','4400128376','お客様番号 4400128376');dates(r,'billing_date','ご請求日','2025年3月10日');dates(r,'target_month','対象年月','2025年2月分');period(r,'ご使用期間',re.search(r'ご使用期間\s+(\S+)',seg)[1],p);q=re.search(r'ご使用量\s+([\d,]+) kWh',seg)[1];use(r,num(q),'kWh','ご使用量 '+q+' kWh',p);a=re.search(r'拠点小計（税込）\s+([\d,]+)',seg)[1];put(r,'billed_amount',num(a),'拠点小計（税込） '+a,p);elines(r,seg,p)
d['totals']=[dict(label='総合計',amount=183115,usage_amount=4682,usage_unit='kWh',evidence=ev('使用量(kWh)　請求金額(円)\n総合計　4,682　183,115'))];f='e6e7707b15';d=doc(f,'electricity','東和電力サービス株式会社');r=record(d)
for k,h,v in [('customer_number','お客様番号','0012457830'),('contract_number','契約番号','K-2201-04471'),('site_name','ご使用場所','港南工場')]:put(r,k,v,h+' '+v)
dates(r,'billing_date','請求日','2025年6月19日');dates(r,'target_month','対象年月','2025年6月分');period(r,'ご使用期間','2025年5月14日 ～ 2025年6月12日');use(r,842,'kWh','ご使用量\n842 kWh');put(r,'billed_amount',36596,'ご請求金額（税込）\n36,596 円');elines(r,(root/(f+'.txt')).read_text(),1)
res={'schema_version':'1.0','documents':docs};schema=json.loads(Path('spec/invoice_extraction.schema.json').read_text());Draft202012Validator(schema).validate(res);assert sorted(x['file_name'] for x in docs)==sorted(x.name for x in Path('input').glob('*.pdf'))
for d in docs:
 with fitz.open(Path('input')/d['file_name']) as pdf:
  pages=len(pdf); actual=[''.join(t.split()) for t in (root/(d['file_name'][:-4]+'.txt')).read_text().split('\f')];
  for e in chain(d['evidence'].values(),*(r['evidence'].values() for r in d['records']), (l['evidence'] for r in d['records'] for l in r['line_items']),(v['evidence'] for v in d['totals'])):
   assert 1<=e['page']<=pages
   if actual[e['page']-1]:assert all(''.join(part.split()) in actual[e['page']-1] for part in e['text'].split('\n')),e
 for r in d['records']:assert r['billed_amount']==sum(l['amount'] for l in r['line_items']),r
 for t in d['totals']:
  for a,b in [('amount','billed_amount'),('usage_amount','usage_amount')]:assert t[a]==sum(r[b] for r in d['records'])
print([(d['file_name'],len(d['records']),[len(r['line_items']) for r in d['records']]) for d in docs]);(out/'results.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n')
