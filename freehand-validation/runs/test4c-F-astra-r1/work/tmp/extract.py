from pathlib import Path
import json,re,collections,jsonschema
from datetime import date
base=Path('tmp'); sources={p.stem: (base/(p.stem+'.txt')).read_text() for p in sorted(Path('input').glob('*.pdf'))}
def ev(s): return {'page':1,'text':s}
def num(s):
 s=s.replace(',','');return float(s) if '.' in s else int(s)
def iso(s):
 v=list(map(int,re.findall(r'\d+',s)));v[0]+=2018 if '令和' in s else 0
 return date(*v).isoformat() if len(v)==3 else '%04d-%02d'%tuple(v)
# Scans: transcribe the printed cells after checking the source images.
def scanwater(issuer,issued,site,cust,month,period,usage,total,items):
 return f'''水道料金・下水道使用料のお知らせ
{issuer}
発行日 {issued}
お客さま番号 水栓番号
{cust}
ご使用場所 請求月
{site} {month}
使用期間 {period}
使用水量 ご請求金額
{usage} m³ {total} 円
'''+ '\n'.join(k+' '+v for k,v in zip(['水道料金 基本料金','水道料金 従量料金','下水道使用料 基本使用料','下水道使用料 従量使用料'],items.split()))
sources['48e8b34f20']=scanwater('みずほ台市上下水道局','令和7年8月18日','緑町店','05-366-5774','令和7年8月分','令和7年7月10日～令和7年8月7日','38','9,784','1,170 4,434 560 3,620')
for n in ('4e346dccc1','4e7da3151d'):
 sources[n]=scanwater('西海県いずみ広域水道企業団','2025年8月6日','ひかり台第三クリニック','0233-18-9907','2025年7月分','2025年6月27日～2025年7月28日','66','19,484','1,170 9,654 560 8,100')
sources['d257daec41']=scanwater('みずほ台市上下水道局','2025年10月27日','みずほ台第二倉庫','03-118-4471','2025年10月分','2025年9月9日～2025年10月8日','47','13,291','1,950 5,901 560 4,880')
sources['96febcef4a']='''あさひ市水道部 上下水道料金 請求書
請求日：2025年9月19日
お客様番号 000732266
施設名 あさひ中央第二店
対象 2025年9月
使用期間 2025年8月12日 から 2025年9月10日 まで
使用水量 85 m³
水道料金 基本料金 口径25mm 1,950
水道料金 従量料金 85m³ 13,530
下水道使用料 基本使用料 560
下水道使用料 従量使用料 85m³ 11,425
請求金額合計 27,465'''
sources['a8ab4eaa3e']='''電気ご使用量のお知らせ 兼 ご請求書
さくら電灯合同会社
請求日 2025年11月12日
お客様番号 0004471118 契約番号 SD-118-4002
ご使用場所 ひかり第一工場 ご契約種別 低圧電力
ご使用期間 2025年10月1日 ～ 2025年10月31日 対象年月 2025年10月分
ご使用量 ご請求金額（税込）
9,820 kWh 292,804 円
基本料金 40kW×1,100.00円×(185-90)/100 41,800
電力量料金 9,820kWh×18.50円 181,670
燃料費調整額 9,820kWh×+0.37円 3,633
再エネ発電賦課金 9,820kWh×3.98円 39,083
消費税等（10%） 10% 26,618'''
sources['b380323616']='''電気ご使用量のお知らせ 兼 ご請求書
北陽エナジー株式会社
請求日 令和7年11月17日
お客様番号 0031477520 契約番号 HY-0072-480
ご使用場所 いずみ本町営業所 ご契約種別 従量電灯C
ご使用期間 令和7年10月9日 ～ 令和7年11月7日 対象年月 令和7年11月分
ご使用量 ご請求金額（税込）
702 kWh 28,830 円
基本料金 8kVA 2,494
電力量料金（第1段階） 120kWh×29.80円 3,576
電力量料金（第2段階） 180kWh×36.40円 6,552
電力量料金（第3段階） 402kWh×40.49円 16,276
燃料費調整額 702kWh×-2.31円 -1,621
再エネ発電賦課金 702kWh×3.98円 2,793
前月分調整額（検針誤りによる精算） 10月分 −40kWh -1,240'''
sources['9de53ba1ab']='''電気ご使用量のお知らせ 兼 ご請求書
東和電力サービス株式会社
2025/11/10 13:52 FROM:0120-000-481 東和電力サービス 料金センター P.001/001'''
sources['b89c7dee6a']='''廃棄物収集運搬・処分 委託料金明細書
エコサイクル産業株式会社
お客様番号 E-0093318 発行日 2025.11.07
契約番号 EC-2024-207 対象年月 2025年10月
排出場所 いずみ配送第二センター 収集期間 2025.10.01-2025.10.31
10/04 一般廃棄物（可燃） 394.1 kg 36円/kg 14,187
10/06 一般廃棄物（不燃） 250.7 kg 61円/kg 15,292
10/10 一般廃棄物（可燃） 880.1 kg 36円/kg 31,683
10/11 一般廃棄物（不燃） 318 kg 61円/kg 19,398
10/27 一般廃棄物（可燃） 173.5 kg 36円/kg 6,246
消費税（10%） 10% 8,680
総重量 2,016.4 kg
ご請求額(税込) 95,486 円'''
fields='site_name customer_number contract_number billing_date usage_start_date usage_end_date target_month usage_amount usage_unit billed_amount'.split()
def record():return dict.fromkeys(fields)|{'line_items':[],'evidence':{}}
def put(k,v,s):r[k]=v;r['evidence'][k]=ev(s)
def usage(q,u,s):put('usage_amount',num(q),s);put('usage_unit',{'m³':'m3'}.get(u,u),s)
docs={}; datepat=r'(?:令和\d+年\d+月\d+日|\d{4}年\d+月\d+日|\d{4}[/.]\d{2}[/.]\d{2})';mp=r'(?:令和\d+|\d{4})年\d+月分?'; np=r'[\d,]+(?:\.\d+)?'
for n,raw in sources.items():
 text='\n'.join(' '.join(s.split()) for s in raw.splitlines() if s.strip()); first=text.splitlines()[0];typ='electricity' if '電気' in first else 'water' if '水道' in first else 'waste'
 issuer=re.search(r'^〒\S+ (.+)$',text,re.M);issuer=issuer[1] if issuer else (first.split()[0] if '上下水道料金 請求書' in first else text.splitlines()[1]);d=docs[n]=dict(file_name=n+'.pdf',document_type=typ,issuer=issuer,evidence={'issuer':ev(issuer)},records=[],totals=[],status='success',review_reasons=[])
 if n=='9de53ba1ab':continue
 r=record()
 def search(p):return re.search(p,text,re.M)
 def simple(k,label,val,fn=lambda v:v):
  m=search('(?:'+label+')'+r'[:：]?\s*('+val+')');
  if m:put(k,fn(m[1]),m[0])
 simple('billing_date',r'(?:ご?請求日|発行日)',datepat,iso)
 simple('target_month','対象年月|対象月|^対象 ',mp,iso)
 per=search(r'(?:ご使用期間|使用期間|収集期間|作業期間) ('+datepat+r')\s*(?:～|から|-)\s*('+datepat+r')(?: まで)?'); assert per,n
 for i,k in enumerate(['usage_start_date','usage_end_date'],1):put(k,iso(per[i]),per[0])
 if '総括' in first:
  head=search(r'^No\..+$')[0]; template=r
  for m in re.finditer(r'^\d+ (\S+) (\S+) (\S+) .+? ([\d,]+) ([\d,]+)$',text,re.M):
   import copy
   r=copy.deepcopy(template);s=head+'\n'+m[0];
   for i,k in enumerate(fields[:3],1):put(k,m[i],s)
   usage(m[4],'kWh',s);put('billed_amount',num(m[5]),s);d['records'].append(r)
  m=search(r'^合計 ([\d,]+) ([\d,]+)$');d['totals']=[dict(label='合計',usage_amount=num(m[1]),usage_unit='kWh',amount=num(m[2]),evidence=ev(head+'\n'+m[0]))];continue
 simple('customer_number',r'お客様番号|顧客コード',r'[\w-]+');simple('contract_number','契約番号',r'[\w-]+');simple('site_name','^ご使用場所 |^施設名 |^排出事業場 |^排出場所 ',r'\S+')
 if 'お客さま番号 水栓番号' in text:
  m=search(r'お客さま番号 水栓番号\n(\S+)');put('customer_number',m[1],'お客さま番号\n'+m[1]);m=search(r'ご使用場所 請求月\n(\S+) ('+mp+')');put('site_name',m[1],'ご使用場所\n'+m[1]);put('target_month',iso(m[2]),'請求月\n'+m[2])
 m=search(r'^(ご使用量|使用水量) ((?:今回)?ご請求金額(?:（税込）)?)\n('+np+') (kWh|m³) ('+np+') 円');
 if m:usage(m[3],m[4],m[1]+'\n'+m[3]+' '+m[4]);put('billed_amount',num(m[5]),m[2]+'\n'+m[5]+' 円')
 else:
  m=search(r'^(?:収集量合計|総重量|使用水量) ('+np+') (kg|m³)');usage(m[1],m[2],m[0]);simple('billed_amount',r'請求金額合計 |ご請求金額（税込） ¥|ご請求額\(税込\) ',np,num)
 for l in text.splitlines():
  if not re.match(r'^(?:基本料金|電力量料金|燃料費調整額|再エネ発電賦課金|消費税|前月分調整額|水道料金 |下水道使用料 |\d+/\d+ |車両費)',l):continue
  cells=l.split();desc=cells[0];q=u=None
  if re.match(r'^\d+/\d+ ',l) or l.startswith('車両費'):
   m=re.fullmatch(r'(?:\d+/\d+ )?(.+?) ('+np+r') (kg|回) \S+ ([\d,]+)',l);assert m,l;desc,q,u=m[1],m[2],m[3]
  elif desc in ('水道料金','下水道使用料'):desc+=' '+cells[1]
  if q is None:
   m=re.search(r' ([-−]?[\d,]+)(kWh|kVA|kW|m³)',l);q,u=(m[1].replace('−','-'),m[2]) if m else (None,None)
  it=dict(description=desc,amount=num(cells[-1]),evidence=ev(l));
  if q is not None:it.update(quantity=num(q),quantity_unit=u)
  r['line_items'].append(it)
 d['records'].append(r)
 assert all(r[k] is not None for k in fields if k!='contract_number'),(n,r)
def mark(n,code,detail,related,*,field=None,idx=None,out=False):
 d=docs[n];d['status']='out_of_scope' if out else 'needs_review';r=dict(code=code,detail=detail,related_files=[docs[k]['file_name'] for k in related]);
 if field:r['field']=field
 if idx is not None:r['record_index']=idx
 d['review_reasons'].append(r)
 if out:d['records']=[]
mark('ee5a28e67a','superseded','汐見町事務所8月分。9月12日付訂正版が9月3日付の請求書を破棄するよう指定している。',['6f26f6fc7e'],out=True)
mark('f4e4f1c537','superseded','みずほ台第二倉庫10月分。10月27日付のお知らせが検針値を訂正し、10月16日発行分を無効としている。',['d257daec41'],out=True)
mark('48ebc415b3','duplicate','「再発行」表示あり。ひかり資材置場10月分の原本と2,341.1 kg・91,548円が一致。',['c6e13ffef3'],out=True)
mark('9de53ba1ab','duplicate','FAX送信ヘッダあり。港南第三工場10月分の原本と2,387 kWh・84,771円が一致。',['d0f51cbab1'],out=True)
mark('4e7da3151d','duplicate','ひかり台第三クリニック7月分の同内容の画像帳票（66 m³・19,484円）。両方とも控・再発行等の表示やテキスト層がなく、ファイル名の辞書順で先の帳票を採用。',['4e346dccc1'],out=True)
def pair(a,b,code,detail,field,idxa=0,idxb=0):
 for n,o,i in ((a,b,idxa),(b,a,idxb)):mark(n,code,detail,[o],field=field,idx=i)
pair('47284789bc','96febcef4a','conflicting_documents','あさひ中央第二店9月分。訂正の表示がなく、使用水量が58 m³と85 m³で異なる。','usage_amount')
pair('47284789bc','96febcef4a','conflicting_documents','同一請求の税込金額が17,232円と27,465円で異なる。原本の優先順位では解消できない。','billed_amount')
for n,o,f in [('d7a378fc05','dc2b20e0ef','current_meter_reading'),('dc2b20e0ef','d7a378fc05','previous_meter_reading')]: mark(n,'cross_document_inconsistency','水栓 AS-25-1185：10月分「今回指針 22,810」と11月分「前回指針 22,801」が不一致。',[o],field=f,idx=0)
# Match summary rows before dropping records that are already represented individually.
def key(d,r):return tuple([d['issuer']]+[r[k] for k in ['customer_number','site_name','contract_number','target_month']])
bykey={key(d,r):(n,r) for n,d in docs.items() if not d['totals'] for r in d['records']}
for n,d in docs.items():
 if not d['totals']:continue
 keep=[];related=[]
 for r in d['records']:
  match=bykey.get(key(d,r));
  if not match:keep.append(r);continue
  o,other=match;related.append(o)
  for k in ['billed_amount','usage_amount']:
   if r[k]!=other[k]:pair(n,o,'cross_document_inconsistency',f"{r['site_name']}（{r['contract_number']}）の請求金額：総括は{r[k]:,}円、個別は{other[k]:,}円。使用量は双方とも{r['usage_amount']:,} kWh。",k,None,0)
 d['records']=keep
 if not keep and d['status']=='success':mark(n,'covered_by_other_documents','総括の全拠点について個別請求書があり、契約別の使用量・請求金額が一致。',related,out=True)
res=dict(schema_version='1.0',documents=list(docs.values()));outpath=Path('output/results.json');outpath.write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n');res=json.loads(outpath.read_text());jsonschema.Draft202012Validator(json.load(open('spec/invoice_extraction.schema.json'))).validate(res)
assert sorted(d['file_name'] for d in res['documents'])==sorted(p.name for p in Path('input').glob('*.pdf'))
for d in docs.values():
 for r in d['records']:
  if r['line_items']:assert sum(it['amount'] for it in r['line_items'])==r['billed_amount']
  assert all(r[k] is not None for k in ('site_name','customer_number','usage_amount','usage_unit','billed_amount','target_month'))
  assert set(r['evidence'])=={k for k in fields if r[k] is not None}
 for reason in d['review_reasons']:assert set(reason['related_files'])<={a['file_name'] for a in docs.values()}-{d['file_name']}
print(collections.Counter(d['status'] for d in docs.values()),sum(len(d['records']) for d in docs.values()),sum(len(r['line_items']) for d in docs.values() for r in d['records']))
