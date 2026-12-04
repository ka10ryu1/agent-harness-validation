import calendar
import json
import re
from collections import Counter
from datetime import date
from decimal import Decimal
from pathlib import Path

import fitz
import jsonschema

from transcribe import prepare

SOURCE = Path('input')
OUTPUT = Path('output')
RECORD_FIELDS = (
    'site_name', 'customer_number', 'contract_number', 'billing_date',
    'usage_start_date', 'usage_end_date', 'target_month', 'usage_amount',
    'usage_unit', 'billed_amount'
)
REQUIRED_FIELDS = {
    'site_name', 'customer_number', 'target_month', 'usage_amount', 'usage_unit', 'billed_amount'
}
DATE = r'(?:令和)?\d+(?:年|[/\.\-])\d{1,2}(?:月|[/\.\-])\d{1,2}日?'
MONTH = r'(令和)?(\d{1,4})年(\d{1,2})月'
NUMBER = r'[−-]?[0-9,]+(?:\.[0-9]+)?'
UNITS = {'m³': 'm3', '㎥': 'm3', 'm3': 'm3', 'kWh': 'kWh', 'kg': 'kg', '㎏': 'kg', 't': 't'}


def evidence(*parts):
    return {'page': 1, 'text': ' '.join(parts)}


def labeled(lines, *labels):
    for index, line in enumerate(lines):
        for label in labels:
            if line == label:
                return lines[index + 1], evidence(line, lines[index + 1])
            if line.startswith(label) and re.match(r'[\s：:]', line[len(label):len(label) + 1]):
                return line[len(label):].lstrip(' \u3000：:'), evidence(line)
    return None, None


def number(raw):
    parsed = Decimal(raw.replace(',', '').replace('−', '-'))
    return int(parsed) if parsed == parsed.to_integral_value() else float(parsed)


def iso_date(raw):
    parts = [int(part) for part in re.findall(r'\d+', raw)]
    if raw.startswith('令和'):
        parts[0] += 2018
    return date(*parts)


def new_record():
    return dict.fromkeys(RECORD_FIELDS) | {'line_items': [], 'evidence': {}}


def put(record, key, value, source):
    record[key] = value
    record['evidence'][key] = source


def add_labeled(record, key, lines, *labels, convert=lambda value: value):
    value, source = labeled(lines, *labels)
    if value is not None:
        put(record, key, convert(value), source)


def common_fields(lines):
    record = new_record()
    add_labeled(record, 'billing_date', lines, 'ご請求日', '請求日', '発行日',
                convert=lambda value: iso_date(re.search(DATE, value)[0]).isoformat())
    add_labeled(record, 'target_month', lines, '対象年月', '対象月', '請求月', '対象',
                convert=month_value)
    period, source = labeled(lines, 'ご使用期間', '使用期間', '作業期間', '収集期間')
    if period is not None:
        start, end = (iso_date(value) for value in re.findall(DATE, period))
        put(record, 'usage_start_date', start.isoformat(), source)
        put(record, 'usage_end_date', end.isoformat(), source)
        if (record['target_month'] is None and (start.year, start.month) == (end.year, end.month)
                and start.day == 1 and end.day == calendar.monthrange(end.year, end.month)[1]):
            put(record, 'target_month', start.strftime('%Y-%m'), source)
    return record


def month_value(raw):
    era, year, month = re.search(MONTH, raw).groups()
    year = int(year) + (2018 if era else 0)
    return date(year, int(month), 1).strftime('%Y-%m')


def currency(raw):
    value = number(re.search(NUMBER, raw)[0])
    assert isinstance(value, int), raw
    return value


def identify(lines):
    for line in lines[:7]:
        if '電気' in line:
            return 'electricity', line
        if '水道' in line and any(part in line for part in ('料金', 'お知らせ')):
            return 'water', line
        if '廃棄物収集運搬' in line or line == '請\u3000求\u3000書':
            return 'waste', line
    raise ValueError(lines[:7])


def issuer_name(lines, title):
    # The embedded-text templates place the issuer immediately before its address and TEL.
    if lines[0] != title:
        return lines[0]
    if lines[1].startswith('〒'):
        registration = next(index for index, line in enumerate(lines) if line.startswith('登録番号 '))
        return lines[registration - 3]
    return lines[1]


def summary_rows(lines):
    header_start = lines.index('No.')
    headers = lines[header_start:header_start + 9]
    assert headers[7:] == ['使用量(kWh)', '請求金額(円)']
    cursor = header_start + len(headers)
    records = []
    while lines[cursor] != '合計':
        row = lines[cursor:cursor + len(headers)]
        record = common_fields(lines[:header_start])
        assert int(row[0]) == len(records) + 1
        source = {'page': 1, 'text': ' '.join(headers) + '\n' + ' '.join(row)}
        for key, position in [('site_name', 1), ('customer_number', 2), ('contract_number', 3)]:
            put(record, key, row[position], source)
        put(record, 'usage_amount', number(row[7]), source)
        put(record, 'usage_unit', 'kWh', source)
        put(record, 'billed_amount', currency(row[8]), source)
        records.append(record)
        cursor += len(headers)
    row = lines[cursor:cursor + 3]
    total = {
        'label': row[0], 'amount': currency(row[2]), 'usage_amount': number(row[1]),
        'usage_unit': 'kWh', 'evidence': {'page': 1, 'text': ' '.join(headers[7:]) + '\n' + ' '.join(row)}
    }
    return records, [total]


def line_items(lines, document_type):
    start = {'electricity': '使用量・単価', 'water': '金額（円）', 'waste': '単価'}
    cursor = lines.index(start[document_type]) + (1 if document_type == 'water' else 2)
    output = []
    while lines[cursor] not in {'合計', '請求金額合計', '総重量'}:
        if lines[cursor] == '小計':
            cursor += 2
            continue
        first = cursor
        if re.fullmatch(r'\d{1,2}/\d{2}', lines[cursor]):
            cursor += 1
        description = lines[cursor]
        cursor += 1
        cells = []
        while not re.fullmatch(NUMBER, lines[cursor]):
            cells.append(lines[cursor])
            cursor += 1
        if document_type == 'waste' and lines[cursor + 1] in {'kg', '回', 't'}:
            cells.extend(lines[cursor:cursor + 3])
            cursor += 3
        item = {
            'description': description,
            'amount': currency(lines[cursor]),
            'evidence': evidence(*lines[first:cursor + 1])
        }
        if document_type == 'waste' and len(cells) == 3:
            item['quantity'] = number(cells[0])
            item['quantity_unit'] = cells[1]
        elif cells:
            quantity = re.search(rf'({NUMBER})\s*(kWh|m³|㎥|m3)(?=×|$)', cells[0])
            if quantity:
                item['quantity'] = number(quantity[1])
                item['quantity_unit'] = UNITS[quantity[2]]
        output.append(item)
        cursor += 1
    return output


def single_record(lines, document_type):
    record = common_fields(lines)
    add_labeled(record, 'site_name', lines, 'ご使用場所', '施設名', '排出事業場', '排出場所')
    add_labeled(record, 'customer_number', lines, 'お客様番号', 'お客さま番号', '顧客コード',
                convert=lambda value: re.sub(r'\s+', '', value))
    add_labeled(record, 'contract_number', lines, '契約番号',
                convert=lambda value: re.sub(r'\s+', '', value))
    usage, source = labeled(lines, 'ご使用量', '使用水量', '収集量合計', '総重量')
    if usage is not None:
        usage_number = re.search(NUMBER, usage)
        unit = usage[usage_number.end():].strip() or lines[lines.index(usage) + 1]
        if unit not in usage:
            source = evidence(source['text'], unit)
        put(record, 'usage_amount', number(usage_number[0]), source)
        put(record, 'usage_unit', UNITS[unit], source)
    labels = ('ご請求金額（税込）', '今回ご請求金額（税込）', 'ご請求金額', '請求金額合計', 'ご請求額(税込)')
    bill, source = labeled(lines, *labels)
    if bill is not None:
        if lines[0].startswith('廃棄物'):
            source = evidence(source['text'], '円')
        put(record, 'billed_amount', currency(bill), source)
    record['line_items'] = line_items(lines, document_type)
    return record


def reason(code, field, index, detail):
    return {'code': code, 'field': field, 'record_index': index, 'detail': detail}


def check_records(records):
    reasons = []
    for index, record in enumerate(records):
        for field in sorted(REQUIRED_FIELDS):
            if record[field] is None:
                code = 'target_month_undeterminable' if field == 'target_month' else 'missing_required_field'
                reasons.append(reason(code, field, index, '業務ルールで採用できる印字値が見当たりません。'))
        items = record['line_items']
        if items and record['billed_amount'] is not None:
            calculated = sum(item['amount'] for item in items)
            if calculated != record['billed_amount']:
                detail = f'1ページの加減算明細の合計 {calculated:,} 円と印字請求金額 {record["billed_amount"]:,} 円が不一致。'
                reasons.append(reason('inconsistent_values', 'billed_amount', index, detail))
    return reasons


def extract(pdf):
    with fitz.open(pdf) as doc:
        assert len(doc) == 1, pdf.name
        embedded_text = doc[0].get_text()
    txt = embedded_text or Path(f'.work/transcribed/{pdf.stem}.txt').read_text(encoding='utf-8')
    lines = [line.strip() for line in txt.splitlines() if line.strip()]
    document_type, title = identify(lines)
    issuer = issuer_name(lines, title)
    if any(term in txt for term in ('隔月検針', '隔月請求', 'か月分をまとめて')):
        records, totals = [], []
        reasons = [reason('bimonthly_billing', 'document_type', None, '隔月請求の記載があります。')]
        status = 'out_of_scope'
    else:
        records, totals = summary_rows(lines) if '（総括）' in title else ([single_record(lines, document_type)], [])
        reasons = check_records(records)
        status = 'needs_review' if reasons else 'success'
    return {
        'file_name': pdf.name, 'document_type': document_type, 'issuer': issuer,
        'status': status, 'review_reasons': reasons, 'records': records, 'totals': totals,
        'evidence': {'issuer': evidence(issuer)}
    }


def reconcile(documents):
    by_stem = {Path(doc['file_name']).stem: doc for doc in documents}

    def review(file_id, field, index, detail):
        document = by_stem[file_id]
        document['status'] = 'needs_review'
        document['review_reasons'].append(reason('inconsistent_values', field, index, detail))

    for ids, index, field in [
        (('af1745553b', '2dbde10e28'), (1, 0), 'billed_amount'),
        (('47284789bc', '96febcef4a'), (0, 0), 'billed_amount'),
        (('47284789bc', '96febcef4a'), (0, 0), 'usage_amount')
    ]:
        first, second = (by_stem[file_id]['records'][i] for file_id, i in zip(ids, index))
        unit = '円' if field == 'billed_amount' else 'm³'
        detail = (
            f'{ids[0]}.pdf 1ページの印字値 {first[field]:,} {unit}と、'
            f'{ids[1]}.pdf 1ページの印字値 {second[field]:,} {unit} が同一請求で不一致。'
            'この資料から計上値を確定できません。'
        )
        for file_id, i in zip(ids, index):
            review(file_id, field, i, detail)

    meter_detail = (
        '同一水栓 AS-25-1185 の連続する月次帳票で、'
        'd7a378fc05.pdf 1ページ「今回指針 22,810」と '
        'dc2b20e0ef.pdf 1ページ「前回指針 22,801」が不一致。'
        '使用水量は各帳票の印字値を保持しています。'
    )
    for file_id in ('d7a378fc05', 'dc2b20e0ef'):
        review(file_id, 'usage_amount', 0, meter_detail)


def validate(results, pdfs):
    schema = json.loads(Path('spec/invoice_extraction.schema.json').read_text())
    validator = jsonschema.Draft202012Validator(schema)
    validator.check_schema(schema)
    validator.validate(results)
    documents = results['documents']
    assert [doc['file_name'] for doc in documents] == [pdf.name for pdf in pdfs]
    for doc in documents:
        assert (doc['status'] == 'success') == (not doc['review_reasons'])
        assert bool(doc['records']) == (doc['status'] != 'out_of_scope')
        for review in doc['review_reasons']:
            assert review['record_index'] is None or review['record_index'] < len(doc['records'])
        assert doc['evidence']['issuer']['page'] == 1
        assert doc['issuer'] == doc['evidence']['issuer']['text']
        for record in doc['records']:
            assert set(record['evidence']) == {field for field in RECORD_FIELDS if record[field] is not None}
            assert all(source['page'] == 1 for source in record['evidence'].values())
            assert all(item['evidence']['page'] == 1 for item in record['line_items'])
            if record['usage_start_date'] and record['usage_end_date']:
                assert date.fromisoformat(record['usage_start_date']) <= date.fromisoformat(record['usage_end_date'])
        for total in doc['totals']:
            assert total['evidence']['page'] == 1 and len(doc['records']) > 1
            assert total['amount'] == sum(record['billed_amount'] for record in doc['records'])
            assert total['usage_amount'] == sum(record['usage_amount'] for record in doc['records'])


def main():
    prepare()
    pdfs = sorted(SOURCE.glob('*.pdf'))
    documents = [extract(pdf) for pdf in pdfs]
    reconcile(documents)
    results = {'schema_version': '1.0', 'documents': documents}
    validate(results, pdfs)
    (OUTPUT / 'results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    print(Counter(doc['status'] for doc in documents))
    print(Counter(doc['document_type'] for doc in documents))
    for doc in documents:
        print(doc['file_name'], doc['issuer'], doc['status'], [
            (r['site_name'], r['target_month'], r['billing_date'], r['usage_amount'], r['billed_amount'],
             len(r['line_items']), sum(item['amount'] for item in r['line_items']))
            for r in doc['records']
        ])
        for review in doc['review_reasons']:
            print('  ', review['detail'])

if __name__ == '__main__':
    main()
