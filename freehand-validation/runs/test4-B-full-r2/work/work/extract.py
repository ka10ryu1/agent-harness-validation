from pathlib import Path
import re,json,calendar,datetime,copy
from collections import Counter
import fitz,jsonschema
W=Path('work'); docs={}; keys='site_name customer_number contract_number billing_date usage_start_date usage_end_date target_month usage_amount usage_unit billed_amount'.split()
def doc(pre,typ,issuer):
 global d,p
 p=1; f=next(Path('input').glob(pre+'*.pdf'));d=dict(file_name=f.name,document_type=typ,issuer=issuer,status='success',review_reasons=[],records=[],totals=[],evidence={'issuer':ev(issuer)});docs[pre]=d

def ev(s):return dict(page=p,text=s.strip())
def record():
 global r
 r=dict.fromkeys(keys);r.update(line_items=[],evidence={});d['records'].append(r)
def put(k,v,s):r[k]=v;r['evidence'][k]=ev(s)
def number(s):
 s=s.replace(',','');return float(s) if '.' in s else int(s)
def dt(s):
 n=list(map(int,re.findall(r'\d+',s)));n[0]+=2018 if '令和' in s else 0;return '-'.join(f'{x:02d}' for x in n)
def attrs(s):
 for t in s.split('|'):
  lab,val=t.split(' ',1);k= 'site_name' if lab in '施設名 ご利用場所 ご使用場所 排出場所 排出事業場 拠点名 需要場所'.split() else 'contract_number' if '契約番号' in lab else 'customer_number' if ('番号' in lab or 'コード' in lab) else 'billing_date' if lab.endswith('日') or lab.endswith('日：') else 'target_month';put(k,dt(val) if k in ('billing_date','target_month') else val,t)
def period(s):
 dates=re.findall(r'(?:令和)?\d+(?:年|[/.])\d+(?:月|[/.])\d+日?',s); assert len(dates)==2,s
 for k,v in zip(keys[4:6],dates):put(k,dt(v),s)
def usage(s):
 m=re.search(r'([\d,.]+)\s*(kWh|m³|kg)',s);put('usage_amount',number(m[1]),s);put('usage_unit',m[2].replace('m³','m3'),s)
def bill(s):put('billed_amount',number(re.findall(r'[\d,]+',s)[-1]),s)
def reason(code,k,detail,i=0):d['review_reasons'].append(dict(code=code,field=k,record_index=i,detail=detail));d['status']='out_of_scope' if code=='bimonthly_billing' else 'needs_review'
def li(desc,s):
 obj=dict(description=desc,amount=number(s.split()[-1]),evidence=ev(s));m=re.search(r'([\d,.]+)\s*(kg|回|kWh|m³|kVA|kW|A)(?:\s|×|$)',s)
 if m:obj.update(quantity=number(m[1]),quantity_unit=m[2]);
 r['line_items'].append(obj)
def total(label,a,q,u,s):d['totals'].append(dict(label=label,amount=a,usage_amount=q,usage_unit=u,evidence=ev(s)))
water='water';elec='electricity';waste='waste';west='西海県いずみ広域水道企業団';asahi='あさひ市水道部';miz='みずほ台市上下水道局';sakura='さくら電灯合同会社';minato='みなと新電力株式会社';hoku='北陽エナジー株式会社';towa='東和電力サービス株式会社';green='グリーンフロー環境サービス株式会社';eco='エコサイクル産業株式会社';clean='株式会社クリーンリンク環境'
wateritems=['水道料金 基本料金','水道料金 従量料金','下水道使用料 基本使用料','下水道使用料 従量使用料']; stages=['基本料金']+['電力量料金（第%d段階）'%n for n in range(1,4)]+['燃料費調整額','再エネ発電賦課金'];low=['基本料金','電力量料金','燃料費調整額','再エネ発電賦課金','消費税等（10%）']
def scan(pre,typ,iss,s,per,q,a,labels,rows):
 doc(pre,typ,iss);record();attrs(s);period(per);usage(q);bill(a)
 for l,row in zip(labels,rows.split('|'),strict=True):li(l,l+' '+row)
scan('0cd',water,west,'施設名 いずみ駅前店|お客様番号 0211-40-0068|請求日： 2025年12月12日|対象 2025年12月','使用期間 2025年11月5日 から 2025年12月3日 まで','使用水量 29 m³','請求金額合計 7,057',wateritems,'口径20mm 1,170|29m³ 2,967|560|29m³ 2,360')
scan('d9a3',water,asahi,'施設名 あさひ市民センター前店|お客様番号 000731842|請求日： 2025年2月20日|対象 2025年2月','使用期間 2025年1月16日 から 2025年2月13日 まで','使用水量 64 m³','請求金額合計 18,726',wateritems,'口径20mm 1,170|64m³ 9,246|560|64m³ 7,750')
scan('3c89',water,west,'ご使用場所 いずみ配送センター|お客さま番号 0207-55-0913|請求日 2025年5月23日|対象月 2025年5月分','使用期間 2025年4月15日～2025年5月14日','使用水量 112 m³','ご請求金額 41,848 円',wateritems,'6,100|19,038|560|16,150')
scan('88f4',water,asahi,'ご使用場所 あさひ第三工場|お客さま番号 08-305-2218|発行日 令和7年6月20日|請求月 令和7年6月分','使用期間 令和7年5月13日～令和7年6月11日','使用水量 245 m³','ご請求金額 97,155 円',wateritems,'11,000|46,170|560|39,425')
reason('handwritten_correction','usage_amount','1ページの使用水量「245 m³」に取消線と「254?」の追記がある。印字値245を保持し、訂正の有効性は未確認。')
scan('0e98',elec,sakura,'ご使用場所 ひかり加工センター|お客さま番号 0004418263|契約番号 SD-118-2275|請求日 2025/04/22|対象月 2025/04分','ご使用期間 2025/03/18 ～ 2025/04/16','ご使用量 1,936 kWh','ご請求金額（税込） 58,643 円',low,'12kW×1,100.00円×(185-90)/100 12,540|1,936kWh×18.50円 35,816|1,936kWh×-1.42円 -2,749|1,936kWh×3.98円 7,705|10% 5,331')
scan('d2d6',elec,hoku,'ご使用場所 いずみ営業所|お客様番号 0031275906|契約番号 HY-0072-118|請求日 2025年8月18日|対象年月 2025年7月分','ご使用期間 2025年7月10日 ～ 2025年8月7日','ご使用量 655 kWh','ご請求金額（税込） 28,966 円',stages,'8kVA 2,494|120kWh×29.80円 3,576|180kWh×36.40円 6,552|355kWh×40.49円 14,373|655kWh×-0.97円 -635|655kWh×3.98円 2,606')
scan('f22e',elec,minato,'ご利用場所 あさひ研究棟|お客さま番号 7700512046|ご契約番号 MS-0051180|ご請求日 2025年11月25日|今月のご請求金額 2025年11月ご利用分','ご利用期間 2025年10月22日 - 2025年11月20日','ご使用量 512 kWh','今月のご請求金額 21,671 円',stages,'6kVA 1,870|120kWh×29.80円 3,576|180kWh×36.40円 6,552|212kWh×40.49円 8,583|512kWh×-1.85円 -947|512kWh×3.98円 2,037')
scan('5c9f',elec,minato,'ご利用場所 みなと物流倉庫|お客さま番号 7700604418|ご契約番号 MS-0062395|ご請求日 2025年5月26日|今月のご請求金額 2025年5月ご利用分','ご利用期間 2025年4月21日 - 2025年5月20日','ご使用量 1,204 kWh','今月のご請求金額 55,030 円',stages,'15kVA 4,676|120kWh×29.80円 3,576|180kWh×36.40円 6,552|904kWh×40.49円 36,602|1204kWh×-0.97円 -1,167|1204kWh×3.98円 4,791')
for pre in ['f22e','5c9f']:
 e=docs[pre]['records'][0]['evidence']['target_month'];e['text']=e['text'].split()[-1]

def dated(rows):
 for s in rows.split('|'):
  desc=re.match(r'(?:\d+/\d+ )?(.+?) (?=\d[\d,.]* (?:kg|回)|10%)',s)[1];li(desc,s)
doc('4f14',waste,eco);record();attrs('排出場所 いずみ食品工場|お客様番号 E-0091527|契約番号 EC-2023-118|発行日 2025.04.07|対象年月 2025年3月');period('収集期間 2025.03.01-2025.03.31');usage('総重量 2,531.5 kg');bill('ご請求額(税込) 123,340 円');dated('3/01 一般廃棄物（可燃） 722 kg 36円/kg 25,992|3/07 一般廃棄物（不燃） 750.8 kg 61円/kg 45,798|3/10 一般廃棄物（可燃） 110 kg 36円/kg 3,960|3/11 一般廃棄物（不燃） 89 kg 61円/kg 5,429|3/15 一般廃棄物（可燃） 859.7 kg 36円/kg 30,949|消費税（10%） 10% 11,212')
doc('6895',waste,green);record();attrs('排出事業場 ひかり資材置場|顧客コード G-007219|契約番号 GF-2024-0510|請求日 2025年5月9日|対象月 2025年4月分');period('作業期間 2025年4月1日～2025年4月30日');usage('収集量合計 1,293.1 kg');bill('ご請求金額（税込） ¥61,446');dated('4/03 可燃ごみ 収集運搬 627 kg 34円/kg 21,318|4/07 木くず 処分 81.6 kg 28円/kg 2,284|4/12 可燃ごみ 収集運搬 348 kg 34円/kg 11,832|4/20 木くず 処分 102.3 kg 28円/kg 2,864|4/21 可燃ごみ 収集運搬 134.2 kg 34円/kg 4,562|車両費（2t車） 2 回 6,500円 13,000|消費税（10%） 10% 5,586')
doc('cc38',waste,green);hdr='排出拠点 収集量(kg) 税抜金額 消費税 税込金額';total('合計',157531,4752.6,'kg',hdr+'\n合計 4,752.6 157,531')
for row,items in [('本社事務所 1,741.6 45,808 4,580 50,388','9/05 可燃ごみ 213.1 kg 40円/kg 8,524|9/06 資源ごみ（段ボール） 852 kg 12円/kg 10,224|9/19 可燃ごみ 676.5 kg 40円/kg 27,060|消費税（10%） 10% 4,580'),('東倉庫 1,627.1 60,069 6,006 66,075','9/07 可燃ごみ 755 kg 40円/kg 30,200|9/11 資源ごみ（段ボール） 179.1 kg 12円/kg 2,149|9/28 可燃ごみ 693 kg 40円/kg 27,720|消費税（10%） 10% 6,006'),('港南工場 1,383.9 37,335 3,733 41,068','9/05 可燃ごみ 159.5 kg 40円/kg 6,380|9/16 資源ごみ（段ボール） 643.6 kg 12円/kg 7,723|9/18 可燃ごみ 580.8 kg 40円/kg 23,232|消費税（10%） 10% 3,733')]:
 p=1;record();attrs('お客様番号 C-002741|契約番号 WC-2025-0117|請求日 2025/10/03|対象年月 2025年9月分');period('収集期間 2025/09/01～2025/09/30');cols=row.split();s=hdr+'\n'+row
 for k,v in zip(['site_name','usage_amount','usage_unit','billed_amount'],[cols[0],number(cols[1]),'kg',number(cols[-1])]):put(k,v,s)
 p=2;dated(items)
