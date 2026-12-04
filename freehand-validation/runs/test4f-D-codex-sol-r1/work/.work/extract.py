import calendar
import json
import re
from collections import defaultdict
from datetime import date
from decimal import Decimal
from pathlib import Path

import fitz

WORK = Path('.work')
INPUT = Path('input')
REQUIRED = ('site_name','customer_number','target_month','usage_amount','usage_unit','billed_amount')
FIELDS = ('site_name','customer_number','contract_number','billing_date','usage_start_date','usage_end_date',
          'target_month','usage_amount','usage_unit','billed_amount')
DATE = r'(?:令和\s*)?(?:\d{1,4}|元)(?:年|[/.-])\d{1,2}(?:月|[/.-])\d{1,2}日?'
MONTH = r'(?:令和\s*)?(?:\d{1,4}|元)年\d{1,2}月(?:ご利用分|分|度)?'
NUMBER = r'[+−-]?\d[\d,]*(?:\.\d+)?'
NUM_INT = r'[+−-]?\d[\d,]*'
UNITS = {'kWh':'kWh','m³':'m3','㎥':'m3','m3':'m3','kg':'kg','㎏':'kg','t':'t'}
ISSUERS = {
    '東和電力サービス株式会社':'electricity','北陽エナジー株式会社':'electricity',
    'みなと新電力株式会社':'electricity','さくら電灯合同会社':'electricity',
    '西海県いずみ広域水道企業団':'water','みずほ台市上下水道局':'water','あさひ市水道部':'water',
    'エコサイクル産業株式会社':'waste','株式会社クリーンリンク環境':'waste',
    'グリーンフロー環境サービス株式会社':'waste',
}

def evidence(text):
    return {'page':1, 'text':text}

def put(record, field, value, raw):
    assert value is not None and raw
    record[field] = value
    record['evidence'][field] = evidence(raw)

def new_record():
    return dict.fromkeys(FIELDS) | {'line_items':[], 'evidence':{}}

def num(value):
    number = Decimal(value.replace(',', '').replace('−','-'))
    return int(number) if number == number.to_integral_value() else float(number)

def normal_date(raw):
    parts = [int(n) if n != '元' else 1 for n in re.findall(r'\d+|元',raw)]
    if raw.startswith('令和'):
        parts[0] += 2018
    return date(*parts).isoformat()

def normal_month(raw):
    return normal_date(re.search(r'(?:令和\s*)?(?:\d{1,4}|元)年\d{1,2}月',raw)[0]+'1日')[:7]

def usage(record, raw):
    match = re.search(rf'({NUMBER})\s*(kWh|m³|㎥|m3|kg|㎏|t)\b', raw)
    assert match, raw
    put(record,'usage_amount',num(match[1]),raw)
    put(record,'usage_unit',UNITS[match[2]],raw)

def amount(record, raw):
    match = re.search(NUM_INT,raw)
    assert match,raw
    put(record,'billed_amount',num(match[0]),raw)

def dates(record, field, raw):
    matches = re.findall(DATE,raw)
    if field == 'period':
        assert len(matches) == 2, raw
        for field_name, printed in zip(('usage_start_date','usage_end_date'),matches):
            put(record, field_name, normal_date(printed),raw)
    else:
        assert len(matches) == 1,raw
        put(record,field,normal_date(matches[0]),raw)

def month(record, raw):
    put(record,'target_month',normal_month(re.search(MONTH,raw)[0]),raw)

def reason(doc, code, detail, *, field=None, index=None, related=None):
    item = {'code':code,'detail':detail}
    if field is not None:
        item['field'] = field
    if index is not None:
        item['record_index'] = index
    if related is not None:
        item['related_files'] = sorted(set(related))
    doc['review_reasons'].append(item)
    if doc['status'] != 'out_of_scope':
        doc['status'] = 'needs_review'

def item_from_cells(cells, *, date_column=False, quantity=None, raw=None):
    if date_column and re.fullmatch(r'\d{1,2}/\d{1,2}',cells[0]):
        desc = cells[1]
    else:
        desc = cells[0]
    result = {'description':desc,'amount':num(cells[-1]),'evidence':evidence(raw or '  '.join(cells))}
    if quantity is not None:
        result.update(quantity=num(quantity[0]),quantity_unit=quantity[1])
    return result

def read_items(rows, template):
    items=[]
    header = {'electric':'項目','water':'内訳','asahi':'料金項目','waste':'日付','eco':'収集日','web':'ご請求内訳'}[template]
    start = next(i for i,row in enumerate(rows) if row[0]==header)
    for cells in rows[start+1:]:
        if cells[0] in {'合計','合計（税込）','請求金額合計','総重量'}:
            break
        if cells[0] == '小計':
            continue
        assert re.fullmatch(NUM_INT,cells[-1]), (template,cells)
        quantity = None
        if template in ('waste','eco'):
            if len(cells) == 6:
                quantity = cells[2:4]
            if cells[0].startswith('車両費'):
                quantity = cells[1:3]
        elif len(cells) == 3:
            q = re.match(rf'({NUMBER})\s*(kWh|kVA|kW|m³|㎥|kg|㎏)(?=×|$)',cells[1])
            if q:
                quantity = q.groups()
        items.append(item_from_cells(cells, date_column=template in ('waste','eco'),quantity=quantity))
    return items

def new_doc(name, issuer):
    return {'file_name':name,'document_type':ISSUERS[issuer],'issuer':issuer,'status':'success',
            'review_reasons':[],'records':[],'totals':[],'evidence':{'issuer':evidence(issuer)}}

def text_document(path):
    with fitz.open(path) as pdf:
        text=pdf[0].get_text()
    source=[x.strip() for x in text.splitlines() if x.strip()]
    layout=(WORK / 'layout' / f'{path.stem}.txt').read_text()
    rows=[re.split(r'\s{2,}',x.strip()) for x in layout.splitlines() if x.strip()]
    issuer, = [v for v in ISSUERS if v in source]
    doc = new_doc(path.name,issuer)
    old = re.findall(r'旧請求書番号[：:]([^\n]+)',text)
    old = re.findall(r'[A-Z]+\d+-\d+',' '.join(old))
    invoice = re.search(r'(?m)^請求書番号[：:\s]+([A-Z]+\d+-\d+)',text)
    meta = {'invoice':invoice[1] if invoice else None,'old':old,'medium':'text'}
    if re.search(r'隔月検針|隔月請求|[2２]\s*[かカヶ箇]月分',text):
        reason(doc,'bimonthly_billing','1ページに2か月分の隔月請求の記載あり。')
        doc['status']='out_of_scope'
        return doc,meta

    def field(label):
        for i,value in enumerate(source):
            if value == label:
                return label+' '+source[i+1]
            if re.match(rf'^{re.escape(label)}[：: \u3000]',value):
                return value
        raise ValueError((path,label))

    headings=source[0]
    if headings=='電気料金ご請求書':
        meta['template']='multi'
        start=next(i for i,row in enumerate(rows) if row[0]=='No.')
        for cells in rows[start+1:]:
            raw = '  '.join(cells)
            if cells[0]=='合計':
                doc['totals'].append({'label':cells[0],'amount':num(cells[2]),'usage_amount':num(cells[1]),
                                      'usage_unit':'kWh','evidence':evidence('使用量(kWh)  請求金額(円)\n'+raw)})
                break
            assert len(cells)==9, (path,cells)
            _,site,customer,contract,_,_,_,usage_print,price = cells
            record=new_record()
            dates(record,'billing_date',field('ご請求日'))
            dates(record,'period',field('ご使用期間'))
            month(record,field('対象年月'))
            for name,label,value in (('site_name','拠点名',site),('customer_number','お客様番号',customer),
                                     ('contract_number','契約番号',contract)):
                put(record,name,value,label+'\n'+raw)
            put(record,'usage_amount',num(usage_print),'使用量(kWh)\n'+raw)
            put(record,'usage_unit','kWh','使用量(kWh)\n'+raw)
            put(record,'billed_amount',num(price),'請求金額(円)\n'+raw)
            doc['records'].append(record)
        return doc,meta

    if headings.startswith('電気ご使用量'):
        template='electric'
        labels=('ご使用場所','お客様番号','契約番号','請求日','ご使用期間','対象年月','ご使用量','ご請求金額（税込）')
    elif headings.startswith('水道料金・'):
        template='water'
        labels=('ご使用場所','お客さま番号',None,'発行日','使用期間','請求月','使用水量','ご請求金額')
    elif issuer=='あさひ市水道部':
        template='asahi'
        labels=('施設名','お客様番号',None,'請求日','使用期間','対象','使用水量','請求金額合計')
    elif headings.startswith('廃棄物'):
        template='eco'
        labels=('排出場所','お客様番号','契約番号','発行日','収集期間','対象年月','総重量','ご請求額(税込)')
    elif doc['document_type']=='waste':
        template='waste'
        labels=('排出事業場','顧客コード','契約番号','請求日','作業期間','対象月','収集量合計','ご請求金額（税込）')
    elif 'ご請求のお知らせ（Web明細）' in source:
        template='web'
        labels=('ご利用場所','お客さま番号','ご契約番号','ご請求日','ご利用期間',None,'ご使用量','今月のご請求金額')
    else:
        raise ValueError((path,headings))
    meta['template'] = template
    record=new_record()
    for name,label in zip(FIELDS[:3],labels[:3]):
        if label:
            raw=field(label)
            put(record,name,raw[len(label):].strip(),raw)
    dates(record,'billing_date',field(labels[3]))
    dates(record,'period',field(labels[4]))
    month(record, field(labels[5]) if labels[5] else next(x for x in source if re.fullmatch(MONTH,x)))
    raw = field(labels[6])
    if template=='eco':
        raw += ' ' + source[source.index('総重量')+2]
    usage(record,raw)
    raw = field(labels[7])
    if template=='eco':
        raw += ' ' + source[source.index('ご請求額(税込)')+2]
    amount(record,raw)
    record['line_items']=read_items(rows,template)
    doc['records'].append(record)
    return doc,meta

def load_text():
    documents = {}
    meta = {}
    for path in sorted(INPUT.glob('*.pdf')):
        if (WORK / 'layout' / f'{path.stem}.txt').read_text().strip():
            try:
                documents[path.name],meta[path.name] = text_document(path)
            except Exception as err:
                raise RuntimeError(path) from err
    return documents,meta

if __name__ == '__main__':
    docs, meta = load_text()
    (WORK/'text_results.json').write_text(json.dumps({'docs':docs,'meta':meta},ensure_ascii=False,indent=2))

def load_scans():
    labels_by_template={
        'electric':('ご使用場所','お客様番号','契約番号','請求日','ご使用期間','対象年月','ご使用量','ご請求金額（税込）'),
        'water':('ご使用場所','お客さま番号',None,'発行日','使用期間','請求月','使用水量','ご請求金額'),
        'asahi':('施設名','お客様番号',None,'請求日：','使用期間','対象','使用水量','請求金額合計'),
        'eco':('排出場所','お客様番号','契約番号','発行日','収集期間','対象年月','総重量','ご請求額(税込)'),
        'waste':('排出事業場','顧客コード','契約番号','請求日','作業期間','対象月','収集量合計','ご請求金額（税込）'),
    }
    headers={'electric':'項目','water':'内訳','asahi':'料金項目','waste':'日付','eco':'収集日'}
    docs={}
    meta={}
    for block in (WORK/'scans.txt').read_text().split('@')[1:]:
        block = block.strip().splitlines()
        stem,template=block[0].split()
        name=stem+'.pdf'
        issuer,*cells=block[1].split('|')
        values=cells[:8]
        invoice=cells[8]
        old=cells[9:]
        labels=labels_by_template[template]
        raw=[label+' '+value if label and value else None for label,value in zip(labels,values)]
        record = new_record()
        for field, value, source in zip(FIELDS[:3],values[:3],raw[:3]):
            if source:
                put(record,field,value,source)
        dates(record,'billing_date',raw[3])
        dates(record,'period',raw[4])
        month(record,raw[5])
        usage(record,raw[6])
        amount(record,raw[7])
        rows = [[headers[template]]] + [row.split('|') for row in block[2:]]
        record['line_items'] = read_items(rows,template)
        docs[name] = new_doc(name,issuer)
        docs[name]['records'].append(record)
        meta[name] = {'invoice':invoice,'old':old,'template':template,'medium':'image'}
    return docs,meta
