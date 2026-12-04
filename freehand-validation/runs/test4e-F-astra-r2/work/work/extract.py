from pathlib import Path
import json,re,copy,datetime
import jsonschema
W=Path('work'); O=Path('output');files=sorted(Path('input').glob('*.pdf'));schema=json.loads(Path('spec/invoice_extraction.schema.json').read_text()); docs={}
fields=schema['$defs']['record']['required'][:-2]
def ev(s):return dict(page=1,text=' '.join(s.split()))
def doc(name,kind,issuer):
 d=docs[name]=dict(file_name=name+'.pdf',document_type=kind,issuer=issuer,evidence={'issuer':ev(issuer)},status='success',review_reasons=[],records=[],totals=[]); return d
def rec(d):
 r=dict.fromkeys(fields); r.update(line_items=[],evidence={}); d['records'].append(r);return r
def num(s):
 s=s.replace(',','').replace('−','-');return float(s) if '.' in s else int(s)
def put(r,k,v,s):r[k]=v;r['evidence'][k]=ev(s)
def label(r,k,l,v):put(r,k,v,l+' '+v)
def dateval(s):
 a=list(map(int,re.findall(r'\d+',s)));a[0]+=2018 if '令和' in s else 0
 if len(a)==3: return datetime.date(*a).isoformat()
 assert len(a)==2 and 1<=a[1]<=12;return '%04d-%02d'%tuple(a)
def date(r,k,l,s):put(r,k,dateval(s),l+' '+s)
def period(r,l,s):
 a,b=re.split('～|から|-',s.replace('まで','').strip());
 for k,v in zip(['usage_start_date','usage_end_date'],[a,b]):put(r,k,dateval(v),l+' '+s)
def usage(r,l,s):
 n,u=s.split();put(r,'usage_amount',num(n),l+' '+s);put(r,'usage_unit',{'m³':'m3'}.get(u,u),l+' '+s)
def billed(r,l,s):put(r,'billed_amount',num(re.search(r'[\d,]+',s)[0]),l+' '+s)
def item(r,desc,amt,row,q=None,u=None):
 i=dict(description=desc,amount=num(amt),evidence=ev(row));r['line_items'].append(i)
 if q is not None:i.update(quantity=num(q),quantity_unit=u)
def charge(r,row):
 c=re.split(r'\s{2,}',row.strip()); desc=c[0]; mid=' '.join(c[1:-1]);m=re.search(r'([−\-\d,]+(?:\.\d+)?)(kWh|kVA|kW|m³)',mid);item(r,desc,c[-1],row,*(m.groups() if m else (None,None)))
def common_e(r,cn,contract,site,bd,per,mon):
 label(r,'customer_number','お客様番号',cn);label(r,'site_name','ご使用場所',site);label(r,'contract_number','契約番号',contract);date(r,'billing_date','請求日',bd);period(r,'ご使用期間',per);date(r,'target_month','対象年月',mon)
def common_w(r,cn,site,bd,per,mon,qty,amt,alt=False):
 label(r,'customer_number','お客様番号' if alt else 'お客さま番号',cn);label(r,'site_name','施設名' if alt else 'ご使用場所',site);date(r,'billing_date','請求日：' if alt else '発行日',bd);period(r,'使用期間',per);date(r,'target_month','対象' if alt else '請求月',mon);usage(r,'使用水量',qty);billed(r,'請求金額合計' if alt else 'ご請求金額',amt)
for f in files:
 name=f.stem;txt=(W/(name+'.txt')).read_text().strip();
 if not txt:continue
 lines=[s.strip() for s in txt.splitlines() if s.strip()];t='\n'.join(lines); m=lambda pat:re.search(pat,t).group(1);cols=lambda s:re.split(r'\s{2,}',s.strip());alt='上下水道料金' in lines[0]; issuer=cols(lines[0] if alt else next(s for s in lines if s.startswith('〒')))[0 if alt else -1];typ='electricity' if '電気' in lines[0] else 'water' if '水道' in lines[0] else 'waste';d=doc(name,typ,issuer)
 if '総括' in lines[0]:
  head=next(s for s in lines if s.startswith('No.'));tm,per=re.search(r'対象年月\s+(\S+)\s+ご使用期間\s+(\S+?)（',t).groups()
  for s in lines:
   if re.match(r'^\d+\s',s):
    c=s.split();r=rec(d);date(r,'billing_date','ご請求日',m(r'ご請求日\s+(\S+)'));date(r,'target_month','対象年月',tm);period(r,'ご使用期間',per)
    for k,v in zip(['site_name','customer_number','contract_number','usage_amount','usage_unit','billed_amount'],[c[1],c[2],c[3],num(c[-2]),'kWh',num(c[-1])]):put(r,k,v,head+'\n'+s)
   elif s.startswith('合計'):
    l,q,a=s.split();d['totals'].append(dict(label=l,amount=num(a),usage_amount=num(q),usage_unit='kWh',evidence=ev(head+'\n'+s)))
  continue
 r=rec(d)
 if typ=='electricity':
  common_e(r,m(r'お客様番号\s+(\S+)'),m(r'契約番号\s+(\S+)'),m(r'ご使用場所\s+(\S+)'),m(r'請求日\n([^\n]+)'),m(r'ご使用期間\s+([^\n]+?)\s+対象年月'),m(r'対象年月\s+(\S+)'))
  l=m(r'ご使用量\s+((?:今回)?ご請求金額（税込）)');q,a=re.search(r'([\d,]+ kWh)\s+([\d,]+ 円)',t).groups();usage(r,'ご使用量',q);billed(r,l,a)
  for s in lines:
   if s.startswith(('基本料金','電力量料金','燃料費調整額','再エネ発電賦課金','消費税等（')):charge(r,s)
 elif typ=='water':
  if alt:
   common_w(r,m(r'お客様番号\s+(\S+)'),m(r'施設名\s+(\S+)'),m(r'請求日：(\S+)'),m(r'使用期間\s+([^\n]+)'),m(r'対象\s+(\S+)'),m(r'使用水量\s+([^\n]+)'),m(r'請求金額合計\s+(\S+)'),True)
  else:
   site,mon=re.search(r'ご使用場所\s+請求月\n(\S+)\s+(\S+)',t).groups();q,a=re.search(r'([\d,]+ m³)\s+([\d,]+ 円)',t).groups();common_w(r,m(r'水栓番号\n(\S+)'),site,m(r'発行日\s+(\S+)'),m(r'使用期間\s+(\S+)'),mon,q,a)
  for s in lines:
   if re.match(r'^(水道料金|下水道使用料)\s+',s):charge(r,s)
 else:
  for k,l in [('site_name','排出事業場'),('customer_number','顧客コード'),('contract_number','契約番号')]:label(r,k,l,m(l+r'\s+(\S+)'))
  date(r,'billing_date','請求日',m(r'請求日\s+(\S+)'));date(r,'target_month','対象月',m(r'対象月\s+(\S+)'));period(r,'作業期間',m(r'作業期間\s+(\S+)'));usage(r,'収集量合計',m(r'収集量合計\s+([^\n]+)'));billed(r,'ご請求金額（税込）',m(r'ご請求金額（税込）\s+(¥[\d,]+)'))
  for s in lines:
   if re.match(r'\d+/\d+\s',s) or s.startswith('車両費'):
    c=cols(s);item(r,c[-5],c[-1],s,c[-4],c[-3]);
   elif s.startswith('消費税（'):charge(r,s)
# Transcriptions from the printed cells in the image-only documents.
for name,issuer,cn,contract,site,bd,per,mon,qty,amt,rows in [
 ('1a33b0281a','みなと新電力株式会社','7700733019','MS-0073301','あさひ南営業所','2025/11/11','2025/10/01 ～ 2025/10/30','2025年10月分','1,420 kWh','63,506 円',[
 '基本料金  10kVA  3,117','電力量料金（第1段階）  120kWh×29.80円  3,576','電力量料金（第2段階）  180kWh×36.40円  6,552','電力量料金（第3段階）  1120kWh×40.49円  45,348','燃料費調整額  1420kWh×-0.52円  -738','再エネ発電賦課金  1420kWh×3.98円  5,651']),
 ('4724be9eda','東和電力サービス株式会社','0012930417','K-2201-13311','あさひ北工場','2025年11月7日','2025年10月3日 ～ 2025年11月3日','2025年10月分','3,120 kWh','112,905 円',[
 '基本料金  30kW×1,100.00円×(185-90)/100  31,350','電力量料金  3,120kWh×18.50円  57,720','燃料費調整額  3,120kWh×+0.37円  1,154','再エネ発電賦課金  3,120kWh×3.98円  12,417','消費税等（10%）  10%  10,264']),
 ('a8ab4eaa3e','さくら電灯合同会社','0004471118','SD-118-4002','ひかり第一工場','2025年11月12日','2025年10月1日 ～ 2025年10月31日','2025年10月分','9,820 kWh','292,804 円',[
 '基本料金  40kW×1,100.00円×(185-90)/100  41,800','電力量料金  9,820kWh×18.50円  181,670','燃料費調整額  9,820kWh×+0.37円  3,633','再エネ発電賦課金  9,820kWh×3.98円  39,083','消費税等（10%）  10%  26,618']),
 ('b380323616','北陽エナジー株式会社','0031477520','HY-0072-480','いずみ本町営業所','令和7年11月17日','令和7年10月9日 ～ 令和7年11月7日','令和7年11月分','702 kWh','28,830 円',[
 '基本料金  8kVA  2,494','電力量料金（第1段階）  120kWh×29.80円  3,576','電力量料金（第2段階）  180kWh×36.40円  6,552','電力量料金（第3段階）  402kWh×40.49円  16,276','燃料費調整額  702kWh×-2.31円  -1,621','再エネ発電賦課金  702kWh×3.98円  2,793','前月分調整額（検針誤りによる精算）  10月分 −40kWh  -1,240']),
 ('9de53ba1ab','東和電力サービス株式会社','0012901733','K-2201-12210','港南第三工場','2025年11月7日','2025年10月6日 ～ 2025年11月4日','2025年10月分','2,387 kWh','84,771 円',[
 '基本料金  20kW×1,100.00円×(185-90)/100  20,900','電力量料金  2,387kWh×18.50円  44,159','燃料費調整額  2,387kWh×+1.05円  2,506','再エネ発電賦課金  2,387kWh×3.98円  9,500','消費税等（10%）  10%  7,706'])
]:
 r=rec(doc(name,'electricity',issuer));common_e(r,cn,contract,site,bd,per,mon);usage(r,'ご使用量',qty);billed(r,'ご請求金額（税込）',amt)
 for s in rows:charge(r,s)
wn=['水道料金 基本料金','水道料金 従量料金','下水道使用料 基本使用料','下水道使用料 従量使用料']
for name,issuer,cn,site,bd,per,mon,qty,amt,amounts in [
 ('48e8b34f20','みずほ台市上下水道局','05-366-5774','緑町店','令和7年8月18日','令和7年7月10日～令和7年8月7日','令和7年8月分','38 m³','9,784 円',['1,170','4,434','560','3,620']),
 ('d257daec41','みずほ台市上下水道局','03-118-4471','みずほ台第二倉庫','2025年10月27日','2025年9月9日～2025年10月8日','2025年10月分','47 m³','13,291 円',['1,950','5,901','560','4,880']),
 ('c882dd620b','西海県いずみ広域水道企業団','0233-27-4410','いずみ港町倉庫','2025年10月6日','2025年8月13日～2025年9月11日','2025年9月分','47 m³','13,291 円',['1,950','5,901','560','4,880']),
 *((n,'西海県いずみ広域水道企業団','0233-18-9907','ひかり台第三クリニック','2025年8月6日','2025年6月27日～2025年7月28日','2025年7月分','66 m³','19,484 円',['1,170','9,654','560','8,100']) for n in ['4e7da3151d','4e346dccc1']),
 ('96febcef4a','あさひ市水道部','000732266','あさひ中央第二店','2025年9月19日','2025年8月12日 から 2025年9月10日 まで','2025年9月','85 m³','27,465',['1,950','13,530','560','11,425'])]:
 alt=name=='96febcef4a';r=rec(doc(name,'water',issuer));common_w(r,cn,site,bd,per,mon,qty,amt,alt)
 for des,am,calc in zip(wn,amounts,['口径25mm','85m³','','85m³'] if alt else ['']*4):charge(r,'  '.join(a for a in [des,calc,am] if a))
r=rec(doc('b89c7dee6a','waste','エコサイクル産業株式会社'));label(r,'site_name','排出場所','いずみ配送第二センター');label(r,'customer_number','お客様番号','E-0093318');label(r,'contract_number','契約番号','EC-2024-207');date(r,'billing_date','発行日','2025.11.07');date(r,'target_month','対象年月','2025年10月');period(r,'収集期間','2025.10.01-2025.10.31');usage(r,'総重量','2,016.4 kg');billed(r,'ご請求額(税込)','95,486 円')
for dt,des,q,u,rate,am in [('10/04','一般廃棄物（可燃）','394.1','kg','36円/kg','14,187'),('10/06','一般廃棄物（不燃）','250.7','kg','61円/kg','15,292'),('10/10','一般廃棄物（可燃）','880.1','kg','36円/kg','31,683'),('10/11','一般廃棄物（不燃）','318','kg','61円/kg','19,398'),('10/27','一般廃棄物（可燃）','173.5','kg','36円/kg','6,246')]:item(r,des,am,' '.join((dt,des,q,u,rate,am)),q,u)
item(r,'消費税（10%）','8,680','消費税（10%） 10% 8,680')
# Review distinct assertions about the same service, not multiple versions labelled as such.
def flag(n,i,k,detail):
 d=docs[n];d['status']='needs_review';d['review_reasons'].append(dict(code='inconsistent_values',field=k,record_index=i,detail=detail))
for n,i in [('af1745553b',1),('2dbde10e28',0)]:flag(n,i,'billed_amount','あさひ西センター（MS-0090115）の10月分。af1745553b.pdf p.1 の総括行は83,283円、2dbde10e28.pdf p.1 の個別請求は85,263円。使用量は双方2,406 kWh。訂正・優先順位の記載がなく、自帳票の印字値を保持。')
for n in ['96febcef4a','47284789bc']:
 for k in ['usage_amount','billed_amount']:flag(n,0,k,'あさひ中央第二店、お客様番号000732266、同一発行日・同一期間の9月請求。96febcef4a.pdf p.1 は85 m³・27,465円、47284789bc.pdf p.1 は58 m³・17,232円。どちらが有効かを示す記載がなく、自帳票の印字値を保持。')
for n in ['d7a378fc05','dc2b20e0ef']:flag(n,0,'usage_amount','水栓番号AS-25-1185。d7a378fc05.pdf p.1 の10月分「今回指針 22,810」と、dc2b20e0ef.pdf p.1 の11月分「前回指針 22,801」が連続しない。各月の使用水量は自帳票の印字どおり。')
assert sorted(d['file_name'] for d in docs.values())==[f.name for f in files]
for n,d in sorted(docs.items()):
 for i,r in enumerate(d['records']):
  for k in fields:
   assert (r[k] is not None and k in r['evidence']) or (k=='contract_number' and d['document_type']=='water'),(n,k)
  assert r['usage_start_date']<=r['usage_end_date'];s=sum(x['amount'] for x in r['line_items']);
  if r['line_items'] and s!=r['billed_amount']:flag(n,i,'billed_amount',f'明細の検算値{s:,}円に対し請求額は{r["billed_amount"]:,}円。')
  print(n,r['site_name'],r['customer_number'],r['target_month'],r['usage_amount'],r['billed_amount'],len(r['line_items']),s,d['status'])
 for tot in d['totals']:
  assert tot['amount']==sum(r['billed_amount'] for r in d['records']);assert tot['usage_amount']==sum(r['usage_amount'] for r in d['records'])
result=dict(schema_version='1.0',documents=[docs[f.stem] for f in files]);jsonschema.Draft202012Validator(schema).validate(result);(O/'results.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
