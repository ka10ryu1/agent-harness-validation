import json
from pathlib import Path
from jsonschema import Draft202012Validator

def ev(text): return {'page':1,'text':text}
fields={
'site_name':('いずみ配送センター','ご使用場所\nいずみ配送センター'),
'customer_number':('0207-55-0913','お客さま番号\n0207-55-0913'),
'contract_number':(None,None),
'billing_date':('2025-05-23','請求日 2025年5月23日'),
'usage_start_date':('2025-04-15','2025年4月15日'),
'usage_end_date':('2025-05-14','2025年5月14日'),
' target_month'.strip():('2025-05','対象月\n2025年5月分'),
'usage_amount':(112,'使用水量\n112 m³'), 'usage_unit':('m3','使用水量\n112 m³'),
'billed_amount':(41848,'ご請求金額\n41,848 円')}
r={k:v for k,(v,t) in fields.items()};r['evidence']={k:ev(t) for k,(v,t) in fields.items() if v is not None};r['line_items']=[{'description':label,'amount':a,'evidence':ev(f'{label}　{a:,}')} for label,a in [('水道料金 基本料金',6100),('水道料金 従量料金',19038),('下水道使用料 基本使用料',560),('下水道使用料 従量使用料',16150)]]
issuer='西海県いずみ広域水道企業団';doc={'file_name':'3c89623501.pdf','document_type':'water','issuer':issuer,'status':'success','review_reasons':[],'records':[r],'totals':[],'evidence':{'issuer':ev(issuer)}}
data={'schema_version':'1.0','documents':[doc]};out=Path('output/results.json');out.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n');loaded=json.loads(out.read_text());schema=json.loads(Path('spec/invoice_extraction.schema.json').read_text());Draft202012Validator(schema).validate(loaded);assert sorted(d['file_name'] for d in loaded['documents'])==sorted(p.name for p in Path('input').glob('*.pdf'));assert sum(i['amount'] for i in r['line_items'])==r['billed_amount'];print('検証完了')
