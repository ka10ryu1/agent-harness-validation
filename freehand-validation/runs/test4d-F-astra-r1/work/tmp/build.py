import re,json,glob,datetime,itertools,collections,copy
from pathlib import Path
from jsonschema import Draft202012Validator
O=Path('output'); fields='site_name customer_number contract_number billing_date usage_start_date usage_end_date target_month usage_amount usage_unit billed_amount'.split(); docs={}; fs={p.stem[:4]:p.name for p in Path('input').glob('*.pdf')}; assert len(fs)==len(list(Path('input').glob('*.pdf')))
def ev(t):return dict(page=1,text=t.strip())
def newrec():return dict(**dict.fromkeys(fields),line_items=[],evidence={})
def put(r,k,v,t):r[k]=v;r['evidence'][k]=ev(t)
def num(s):
 v=s.replace(',','');return float(v) if '.' in v else int(v)
def iso(s):
 year,month,*day=map(int,re.findall(r'\d+',s));return f'{year+2018*("令和" in s):04}-{month:02}'+(f'-{day[0]:02}' if day else '')
def doc(n,typ,iss):
 d=docs[n]=dict(file_name=fs[n],document_type=typ,issuer=iss,evidence={'issuer':ev(iss)},records=[],totals=[],status='success',review_reasons=[]);return d
def item(r,desc,a,t,q=None,u=None):
 i=dict(description=desc,amount=num(a),evidence=ev(t));r['line_items'].append(i)
 if q is not None:i.update(quantity=num(q),quantity_unit=u)
def usage(r,val,unit,t):put(r,'usage_amount',num(val),t);put(r,'usage_unit',{'m³':'m3'}.get(unit,unit),t)
D=r'(?:令和)?\d+(?:年|[/.])\d+(?:月|[/.])\d+日?';M=r'(?:令和)?\d+年\d+月(?:分)?';N=r'-?[\d,]+(?:\.\d+)?'
def extract(n,text):
 lines=[' '.join(l.split()) for l in text.splitlines() if l.strip()]; txt='\n'.join(lines)
 def match(p):
  m=re.search(p,txt,re.M);assert m,(n,p);return m
 def get(p):return match(p)[1]
 wt='水道' in lines[0];wa='ご請求金額（税込） ¥' in txt;sm='総括' in lines[0]; alt='上下水道料金 請求書' in lines[0];d=doc(n,'waste' if wa else 'water' if wt else 'electricity',lines[0].split()[0] if alt else get(r'^〒\S+ (.+)$'));r=newrec();d['records']=[r]
 def reg(k,p,fn=lambda s:s):
  m=match(p);put(r,k,fn(m[1]),m[0]);return m
 reg('billing_date',r'(?:ご請求日|請求日|発行日)[ ：\n]+('+D+')',iso)
 m=match(r'((?:ご使用期間|使用期間|作業期間) ('+D+r')(?:\s*[～~]\s*| から )('+D+r')(?: まで)?)');put(r,'usage_start_date',iso(m[2]),m[1]);put(r,'usage_end_date',iso(m[3]),m[1]);
 if sm:
  reg('target_month',r'対象年月 ('+M+')',iso);header=get(r'^(No\..*)$');d['records']=[]
  for l in lines:
   if not re.match(r'^\d+ ',l):continue
   a=l.split();s=copy.deepcopy(r);d['records'].append(s)
   for k,v in zip(fields[:3],a[1:4]):put(s,k,v,header+'\n'+l)
   usage(s,a[-2],'kWh',header+'\n'+l);put(s,'billed_amount',num(a[-1]),header+'\n'+l)
  l=get(r'^(合計 .+)$');_,v,a=l.split();d['totals']=[dict(label='合計',usage_amount=num(v),usage_unit='kWh',amount=num(a),evidence=ev(header+'\n'+l))];return
 if wa:
  reg('customer_number',r'顧客コード (\S+)');reg('contract_number',r'契約番号 (\S+)');reg('site_name',r'排出事業場 (.+)');reg('target_month',r'対象月 ('+M+')',iso);reg('billed_amount',r'ご請求金額（税込） ¥('+N+')',num);m=match(r'収集量合計 ('+N+r') (kg)');usage(r,m[1],m[2],m[0]);
  for l in lines:
   m=re.match(r'(?:\d+/\d+ )?(.+?) ('+N+r') (kg|回) \S+ ('+N+')$',l)
   if m:item(r,m[1],m[4],l,m[2],m[3]);continue
   if l.startswith('消費税（'):item(r,l.split()[0],l.split()[-1],l)
 elif wt:
  if alt:
   reg('site_name',r'施設名 (.+)');reg('customer_number',r'お客様番号 (\S+)');reg('target_month',r'対象 ('+M+')',iso);m=match(r'使用水量 ('+N+r') (m³)');usage(r,m[1],m[2],m[0]);reg('billed_amount',r'請求金額合計 ('+N+')',num)
  else:
   m=match(r'お客さま番号 水栓番号\n(\S+)');put(r,'customer_number',m[1],'お客さま番号\n'+m[1]);m=match(r'ご使用場所 請求月\n(\S+) ('+M+')');put(r,'site_name',m[1],'ご使用場所\n'+m[1]);put(r,'target_month',iso(m[2]),'請求月\n'+m[2]);m=match(r'^('+N+r') (m³) ('+N+r') 円');usage(r,m[1],m[2],'使用水量\n'+m[1]+' '+m[2]);put(r,'billed_amount',num(m[3]),'ご請求金額\n'+m[3]+' 円')
  for l in lines:
   if re.match(r'^(水道料金|下水道使用料) ',l):item(r,' '.join(l.split()[:2]),l.split()[-1],l)
 else:
  reg('site_name',r'ご使用場所 (\S+)');reg('customer_number',r'お客様番号 (\S+)');reg('contract_number',r'契約番号 (\S+)');reg('target_month',r'対象年月 ('+M+')',iso);m=match(r'^('+N+r') (kWh) ('+N+r') 円');usage(r,m[1],m[2],'ご使用量\n'+m[1]+' '+m[2]);put(r,'billed_amount',num(m[3]),get(r'ご使用量 (\S+)')+'\n'+m[3]+' 円');
  for l in lines:
   if l.startswith(('基本料金 ','電力量料金','燃料費調整額','再エネ発電賦課金','消費税等（','前月分調整額')):item(r,l.split()[0],l.split()[-1],l)
for n,name in fs.items():
 text=Path('tmp',name.replace('.pdf','.txt')).read_text().strip()
 if text:extract(n,text)
# OCRで値を確認した画像帳票。日付・単位の正規化前の印字を別に持つ。
waterfees=['水道料金 基本料金','水道料金 従量料金','下水道使用料 基本使用料','下水道使用料 従量使用料'];low=['基本料金','電力量料金','燃料費調整額','再エネ発電賦課金','消費税等（10%）'];tier=['基本料金']+[f'電力量料金（第{i}段階）' for i in range(1,4)]+['燃料費調整額','再エネ発電賦課金']
def scan(n,typ,iss,site,cus,con,bill,start,end,month,u,unit,amt,descs,amounts,labels,calc=None):
 d=doc(n,typ,iss);r=newrec();d['records']=[r]; lab=dict(zip(fields,labels));
 for k,v in zip(fields,(site,cus,con,bill,start,end,month,u,unit,amt)):
  if v is None:continue
  val=v;t=lab[k]+' '+v
  if k in fields[3:7]:val=iso(v)
  if k in fields[7:9]:t=lab['usage_amount']+' '+u+' '+unit;val=num(u) if k=='usage_amount' else {'m³':'m3'}.get(unit,unit)
  if k=='billed_amount':val=num(amt);t=t+(' 円' if not (n=='96fe') else '')
  put(r,k,val,t)
 for i,(desc,a) in enumerate(zip(descs,amounts)):
  item(r,desc,a,' '.join(v for v in [desc,calc[i] if calc else None,a] if v))
 return r
elab=['ご使用場所','お客様番号','契約番号','請求日','ご使用期間','', '対象年月','ご使用量','','ご請求金額（税込）'];wlab=['ご使用場所','お客さま番号',None,'発行日','使用期間','','請求月','使用水量','','ご請求金額'];altlab=['施設名','お客様番号',None,'請求日：','使用期間','','対象','使用水量','','請求金額合計'];blab=['排出場所','お客様番号','契約番号','発行日','収集期間','','対象年月','総重量','','ご請求額（税込）']
scan('a8ab','electricity','さくら電灯合同会社','ひかり第一工場','0004471118','SD-118-4002','2025年11月12日','2025年10月1日','2025年10月31日','2025年10月分','9,820','kWh','292,804',low,['41,800','181,670','3,633','39,083','26,618'],elab,['40kW×1,100.00円×(185-90)/100','9,820kWh×18.50円','9,820kWh×+0.37円','9,820kWh×3.98円','10%'])
scan('4724','electricity','東和電力サービス株式会社','あさひ北工場','0012930417','K-2201-13311','2025年11月7日','2025年10月3日','2025年11月3日','2025年10月分','3,120','kWh','112,905',low,['31,350','57,720','1,154','12,417','10,264'],elab,['30kW×1,100.00円×(185-90)/100','3,120kWh×18.50円','3,120kWh×+0.37円','3,120kWh×3.98円','10%'])
scan('b380','electricity','北陽エナジー株式会社','いずみ本町営業所','0031477520','HY-0072-480','令和7年11月17日','令和7年10月9日','令和7年11月7日','令和7年11月分','702','kWh','28,830',tier+['前月分調整額（検針誤りによる精算）'],['2,494','3,576','6,552','16,276','-1,621','2,793','-1,240'],elab,['8kVA','120kWh×29.80円','180kWh×36.40円','402kWh×40.49円','702kWh×-2.31円','702kWh×3.98円','10月分 -40kWh'])
scan('1a33','electricity','みなと新電力株式会社','あさひ南営業所','7700733019','MS-0073301','2025/11/11','2025/10/01','2025/10/30','2025年10月分','1,420','kWh','63,506',tier,['3,117','3,576','6,552','45,348','-738','5,651'],elab)
scan('48e8','water','みずほ台市上下水道局','緑町店','05-366-5774',None,'令和7年8月18日','令和7年7月10日','令和7年8月7日','令和7年8月分','38','m³','9,784',waterfees,['1,170','4,434','560','3,620'],wlab)
scan('4e7d','water','西海県いずみ広域水道企業団','ひかり台第三クリニック','0233-18-9907',None,'2025年8月6日','2025年6月27日','2025年7月28日','2025年7月分','66','m³','19,484',waterfees,['1,170','9,654','560','8,100'],wlab)
scan('96fe','water','あさひ市水道部','あさひ中央第二店','000732266',None,'2025年9月19日','2025年8月12日','2025年9月10日','2025年9月','85','m³','27,465',waterfees,['1,950','13,530','560','11,425'],altlab,['口径25mm','85m³',None,'85m³'])
scan('d257','water','みずほ台市上下水道局','みずほ台第二倉庫','03-118-4471',None,'2025年10月27日','2025年9月9日','2025年10月8日','2025年10月分','47','m³','13,291',waterfees,['1,950','5,901','560','4,880'],wlab)
r=scan('b89c','waste','エコサイクル産業株式会社','いずみ配送第二センター','E-0093318','EC-2024-207','2025.11.07','2025.10.01','2025.10.31','2025年10月','2,016.4','kg','95,486',[],[],blab)
for day,kind,q,rate,a in [('10/04','可燃','394.1','36','14,187'),('10/06','不燃','250.7','61','15,292'),('10/10','可燃','880.1','36','31,683'),('10/11','不燃','318','61','19,398'),('10/27','可燃','173.5','36','6,246')]:
 desc='一般廃棄物（'+kind+'）';item(r,desc,a,f'{day} {desc} {q} kg {rate}円/kg {a}',q,'kg')
item(r,'消費税（10%）','8,680','消費税（10%） 10% 8,680')
for n,typ,iss in [('9de5','electricity','東和電力サービス株式会社'),('c882','water','西海県いずみ広域水道企業団'),('4e34','water','西海県いずみ広域水道企業団')]:doc(n,typ,iss)
# 判定前に単票内の計数を確認
for n,d in sorted(docs.items()):
 for r in d['records']:
  it=r['line_items'];v=r['billed_amount'];print(n,r['site_name'],r['customer_number'],r['target_month'],r['usage_amount'],v,len(it),sum(i['amount'] for i in it)-v if it else '')
# 発行元・契約・月と本文の訂正指示・各総括行を併用する。
def out(n,related,detail):
 d=docs[n];d.update(status='out_of_scope',records=[],review_reasons=[dict(code='not_booked_cross_document',detail=detail,related_files=[fs[k] for k in related])]);
out('ee5a',['6f26'],'汐見町事務所8月分。9月12日付訂正版が9月3日付旧版の破棄を明記。旧額53,226円を計上せず訂正後53,948円を採用。')
for n,other in [('c04f','1a33'),('1a33','c04f')]:out(n,[other,'ea1c'],'あさひ南営業所10月分。11月19日付再訂正版が11月4日付（60,964円）と11月11日付（63,506円）の双方の破棄を指定。最終版63,577円のみ採用。')
out('3bc0',['dc26','c882'],'いずみ港町倉庫9月分。10月6日付訂正通知で9月24日付は無効。74 m³・23,296円から47 m³・13,291円へ訂正。訂正版のFAXも別請求にしない。')
out('c882',['dc26','3bc0'],'10月7日のFAXヘッダー付き。9月24日発行分を置き換えた10月6日付訂正通知と水栓・指針8,857・47 m³・13,291円が一致。FAX送信日は請求日でなく、訂正版原票のみ採用。')
out('f4e4',['d257'],'みずほ台第二倉庫10月分。10月27日付の訂正通知が10月16日発行分の無効を明記。旧指針18,452ではなく訂正指針18,447の請求を採用。')
out('48eb',['c6e1'],'請求書番号GF-1107-305。11月7日発行分と同一内容である旨、11月20日再発行と明記。原票の91,548円のみ採用。')
out('4e34',['4e7d'],'ひかり台第三クリニック7月分の撮影写し。お客さま番号0233-18-9907・水栓・発行日・66 m³・19,484円および版面が一致。鮮明な正面画像を採用。')
out('9de5',['d0f5'],'港南第三工場のFAX写し。K-2201-12210・対象月・明細・84,771円が原票と一致。11月10日の送信は新規請求ではない。')
out('169c',['3872','a8ab','b9f2'],'ひかり本社・ひかり第一工場・ひかり物流倉庫の全3契約について個別請求書と使用量・金額が一致。明細のある個別票を採用し、総括合計437,071円は参照のみ。')
# 対応契約があること、等しい行だけを除いたことを検算。
def key(d,r):return (d['issuer'],*(r[k] for k in ('customer_number','contract_number','site_name','target_month')))
def trim(n,keys):
 d=docs[n];rs=d['records']; rem=[]
 for k in keys:
  t=docs[k];r=t['records'][0];same=[s for s in rs if key(d,s)==key(t,r)];assert len(same)==1 and all(r[f]==same[0][f] for f in ('usage_amount','usage_unit','billed_amount'));rem+=same
 d['records']=[s for s in rs if s not in rem]
trim('2390',['aabd','5ae7']);trim('af17',['9930']);
def conflict(n,field,others,detail):
 docs[n].update(status='needs_review');docs[n]['review_reasons'].append(dict(code='cross_document_conflict',record_index=0,field=field,related_files=[fs[o] for o in others],detail=detail))
t='あさひ西センター（MS-0090115）10月分は双方2,406 kWhだが、総括83,283円に対し個別85,263円。訂正・優先の指定がなく請求額を確定できない。';conflict('af17','billed_amount',['2dbd'],t+'東センターの一致行は個別票'+fs['9930']+'で計上し、総括のrecordsから除外。');conflict('2dbd','billed_amount',['af17'],t)
for n,other in [('4728','96fe'),('96fe','4728')]:
 for field in ['usage_amount','billed_amount']:conflict(n,field,[other],'あさひ中央第二店、000732266、9月分（8月12日～9月10日）、9月19日請求の同一条件。一方は58 m³・17,232円、他方は85 m³・27,465円。訂正等の記載がなく双方保留。')
for n,other in [('d7a3','dc2b'),('dc2b','d7a3')]:conflict(n,'usage_amount',[other],'あさひ東第二店の同一水栓AS-25-1185。期間が連続するが10月票の「今回指針 22,810」と11月票の「前回指針 22,801」が不一致。使用水量は各票の印字のまま（10月67 m³・11月49 m³）として両月を保留。')
# 検証：網羅性・正規化・計上キー・根拠・明細を個別に検証
res=dict(schema_version='1.0',documents=[docs[n] for n in sorted(docs)]);schema=json.loads(Path('spec/invoice_extraction.schema.json').read_text());Draft202012Validator(schema).validate(res);assert set(docs)==set(fs);assert len(set(fs.values()))==len(res['documents']);keys=[]
for d in docs.values():
 assert bool(d['review_reasons'])==(d['status']!='success');assert d['evidence']['issuer']['page']==1
 for reason in d['review_reasons']:assert all(f in fs.values() and f!=d['file_name'] for f in reason['related_files'])
 for r in d['records']:
  assert all(r[k] is None or r['evidence'][k]['page']==1 for k in fields);assert all(r[k] is not None for k in ('site_name','customer_number','target_month','usage_amount','usage_unit','billed_amount'));assert not r['line_items'] or sum(i['amount'] for i in r['line_items'])==r['billed_amount'];
  for k in fields[3:6]:
   if r[k]:datetime.date.fromisoformat(r[k]);
  if d['status']=='success':keys.append(key(d,r))
assert len(keys)==len(set(keys));(O/'results.json').write_text(json.dumps(res,ensure_ascii=False,indent=2)+'\n');
