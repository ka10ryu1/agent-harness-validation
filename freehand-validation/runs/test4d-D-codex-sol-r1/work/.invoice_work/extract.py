from calendar import monthrange
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path
import json
import re

import fitz
from jsonschema import Draft202012Validator


WORK = Path('.invoice_work')
FIELDS = (
    'site_name', 'customer_number', 'contract_number', 'billing_date',
    'usage_start_date', 'usage_end_date', 'target_month', 'usage_amount',
    'usage_unit', 'billed_amount',
)
REQUIRED = ('site_name', 'customer_number', 'target_month', 'usage_amount',
            'usage_unit', 'billed_amount')
MONTH = r'(?:令和\d+|\d{4})年\d{1,2}月'
DATE = rf'(?:{MONTH}\d{{1,2}}日|\d{{4}}[/.]\d{{1,2}}[/.]\d{{1,2}})'
NUMBER = r'[+−-]?\d[\d,]*(?:\.\d+)?'
UNIT = {'kWh': 'kWh', 'm³': 'm3', '㎥': 'm3', 'm3': 'm3',
        'kg': 'kg', '㎏': 'kg', 't': 't'}
UNIT_PATTERN = '|'.join(UNIT)


def normal_date(raw):
    era = re.fullmatch(r'令和(\d+)年(\d+)月(\d+)日', raw)
    if era:
        year, month, day = map(int, era.groups())
        year += 2018
    else:
        year, month, day = map(int, re.findall(r'\d+', raw))
    return date(year, month, day).isoformat()


def normal_month(raw):
    return normal_date(f'{re.search(MONTH, raw).group()}1日')[:7]


def number(raw):
    clean = raw.replace(',', '').replace('−', '-')
    return float(clean) if '.' in clean else int(clean)


def evidence(raw):
    assert raw.strip()
    return {'page': 1, 'text': raw}


def source_rows(path):
    return [re.split(r' {2,}', line.strip())
            for line in path.read_text().splitlines() if line.strip()]


def raw_row(columns):
    return '  '.join(columns)


def unique_index(rows, test):
    indices = [i for i, row in enumerate(rows) if test(row)]
    assert len(indices) == 1, indices
    return indices[0]


def start_index(rows, label):
    return unique_index(rows, lambda row: row[0] == label)


def new_record():
    return dict.fromkeys(FIELDS) | {'line_items': [], 'evidence': {}}


def set_field(record, name, value, raw):
    assert record[name] is None and value is not None
    record[name] = value
    record['evidence'][name] = evidence(raw)


def assign(record, name, label, raw, normalize=None, separator=' '):
    set_field(record, name, normalize(raw) if normalize else raw,
              f'{label}{separator}{raw}')


def assign_interval(record, label, raw):
    start, end = (normal_date(token) for token in re.findall(DATE, raw))
    assign(record, 'usage_start_date', label, raw, lambda _: start)
    assign(record, 'usage_end_date', label, raw, lambda _: end)


def assign_usage(record, raw, original):
    match = re.fullmatch(rf'({NUMBER})\s*({UNIT_PATTERN})', raw)
    set_field(record, 'usage_amount', number(match[1]), original)
    set_field(record, 'usage_unit', UNIT[match[2]], original)


def assign_billing_date(record, rows):
    match = None
    for idx, row in enumerate(rows):
        for col_no, col in enumerate(row):
            candidate = re.fullmatch(rf'(ご?請求日|発行日)(?:[\s：:]*({DATE}))?', col)
            if candidate:
                assert match is None, rows
                match = (idx, col_no, candidate[2])
    assert match is not None
    idx, col_no, token = match
    col = rows[idx][col_no]
    if token:
        original = col
    elif col_no + 1 < len(rows[idx]):
        token = rows[idx][col_no + 1]
        original = f'{col} {token}'
    else:
        (token,) = rows[idx + 1]
        original = f'{col}\n{token}'
    set_field(record, 'billing_date', normal_date(token), original)


def assign_card_pair(record, rows, usage_label):
    index = start_index(rows, usage_label)
    use_label, amount_label = rows[index]
    usage, charge = rows[index + 1]
    assign_usage(record, usage, f'{use_label}\n{usage}')
    assign(record, 'billed_amount', amount_label, charge,
           lambda value: number(re.fullmatch(rf'({NUMBER})\s*円', value)[1]),
           separator='\n')


def parse_line_items(rows, layout):
    items = []
    for row in rows:
        date_column = layout == 'waste' and re.fullmatch(r'\d{1,2}/\d{1,2}', row[0])
        desc = row[1] if date_column else row[0]
        item = {'description': desc, 'amount': number(row[-1]), 'evidence': evidence(raw_row(row))}
        if layout == 'waste' and (date_column or desc.startswith('車両費')):
            qty, unit = row[-4:-2]
            item.update(quantity=number(qty), quantity_unit=UNIT.get(unit, unit))
        if layout != 'waste' and len(row) == 3:
            qty = re.fullmatch(rf'({NUMBER})\s*({UNIT_PATTERN})(?:×.+)?', row[1])
            if desc.startswith('前月分調整額'):
                qty = re.fullmatch(rf'\d{{1,2}}月分\s+({NUMBER})\s*({UNIT_PATTERN})', row[1])
            if qty:
                item.update(quantity=number(qty[1]), quantity_unit=UNIT[qty[2]])
        items.append(item)
    return items


def parse_summary(rows):
    shared = new_record()
    assign_billing_date(shared, rows)
    common = next(row for row in rows if row[0] == '対象年月')
    if len(common) == 3:
        first, month_value, interval = common
        period_label, period = re.split(r'\s+', interval, maxsplit=1)
    else:
        first, month_value, period_label, period = common
    assign(shared, 'target_month', first, month_value, normal_month)
    assign_interval(shared, period_label, period)
    header = start_index(rows, 'No.')
    last = start_index(rows, '合計')
    records = []
    for row in rows[header + 1:last]:
        seq, site, customer, contract, _, _, _, usage, amount = row
        assert int(seq) == len(records) + 1
        record = shared | {'evidence': shared['evidence'].copy()}
        original = f'{raw_row(rows[header])}\n{raw_row(row)}'
        for field, value in [
            ('site_name', site), ('customer_number', customer), ('contract_number', contract),
            ('usage_amount', number(usage)), ('usage_unit', 'kWh'),
            ('billed_amount', number(amount)),
        ]:
            set_field(record, field, value, original)
        records.append(record)
    label, usage, amount = rows[last]
    total_raw = f'{raw_row(rows[header])}\n{raw_row(rows[last])}'
    totals = [{'label': label, 'amount': number(amount), 'usage_amount': number(usage),
               'usage_unit': 'kWh', 'evidence': evidence(total_raw)}]
    return records, totals


def parse_electricity(rows, record):
    customer_label, customer, contract_label, contract = rows[start_index(rows, 'お客様番号')]
    assign(record, 'customer_number', customer_label, customer)
    assign(record, 'contract_number', contract_label, contract)
    site_label, site, *_ = rows[start_index(rows, 'ご使用場所')]
    assign(record, 'site_name', site_label, site)
    period_label, period, month_label, month = rows[start_index(rows, 'ご使用期間')]
    assign_interval(record, period_label, period)
    assign(record, 'target_month', month_label, month, normal_month)
    assign_card_pair(record, rows, 'ご使用量')
    start = start_index(rows, '項目')
    last = start_index(rows, '合計')
    assert record['billed_amount'] == number(rows[last][-1])
    record['line_items'] = parse_line_items(rows[start + 1:last], 'electricity')


def parse_water_card(rows, record):
    customer_idx = start_index(rows, 'お客さま番号')
    assign(record, 'customer_number', rows[customer_idx][0], rows[customer_idx + 1][0], separator='\n')
    site_idx = start_index(rows, 'ご使用場所')
    site_label, month_label = rows[site_idx]
    site, month = rows[site_idx + 1]
    assign(record, 'site_name', site_label, site, separator='\n')
    assign(record, 'target_month', month_label, month, normal_month, separator='\n')
    _, _, label, interval = rows[start_index(rows, '検針日')]
    assign_interval(record, label, interval)
    assign_card_pair(record, rows, '使用水量')
    start = start_index(rows, '内訳')
    last = start_index(rows, '合計')
    assert record['billed_amount'] == number(rows[last][-1])
    record['line_items'] = parse_line_items(rows[start + 1:last], 'water')


def parse_water_table(rows, record):
    assign(record, 'customer_number', *rows[start_index(rows, 'お客様番号')])
    assign(record, 'site_name', *rows[start_index(rows, '施設名')])
    assign(record, 'target_month', *rows[start_index(rows, '対象')], normal_month)
    assign_interval(record, *rows[start_index(rows, '使用期間')])
    label, usage = rows[start_index(rows, '使用水量')]
    assign_usage(record, usage, f'{label} {usage}')
    start = start_index(rows, '料金項目')
    last = start_index(rows, '請求金額合計')
    assign(record, 'billed_amount', *rows[last], number)
    record['line_items'] = parse_line_items(rows[start + 1:last], 'water')


def parse_waste(rows, record, is_statement):
    if is_statement:
        customer_label, customer, *_ = rows[start_index(rows, 'お客様番号')]
        contract_label, contract, month_label, month = rows[start_index(rows, '契約番号')]
        site_label, site, period_label, period = rows[start_index(rows, '排出場所')]
        amount_label, amount, yen = rows[start_index(rows, 'ご請求額(税込)')]
        set_field(record, 'billed_amount', number(amount), f'{amount_label} {amount} {yen}')
        usage = rows[start_index(rows, '総重量')]
        details = rows[start_index(rows, '収集日') + 1:start_index(rows, '総重量')]
    else:
        customer_label, customer, contract_label, contract = rows[start_index(rows, '顧客コード')]
        site_label, site = rows[start_index(rows, '排出事業場')]
        month_label, month = rows[start_index(rows, '対象月')]
        period_label, period = rows[start_index(rows, '作業期間')]
        amount_label, amount = rows[start_index(rows, 'ご請求金額（税込）')]
        assign(record, 'billed_amount', amount_label, amount, lambda value: number(value.removeprefix('¥')))
        usage = rows[start_index(rows, '収集量合計')]
        details = rows[start_index(rows, '日付') + 1:start_index(rows, '合計')]
        assert record['billed_amount'] == number(rows[start_index(rows, '合計')][-1])
        details = [row for row in details if row[0] != '小計']
    assign(record, 'customer_number', customer_label, customer)
    assign(record, 'contract_number', contract_label, contract)
    assign(record, 'site_name', site_label, site)
    assign(record, 'target_month', month_label, month, normal_month)
    assign_interval(record, period_label, period)
    assign_usage(record, ' '.join(usage[1:]), raw_row(usage))
    record['line_items'] = parse_line_items(details, 'waste')


def document(path):
    embedded = WORK / 'text' / f'{path.stem}.txt'
    transcribed = WORK / 'transcribed' / f'{path.stem}.txt'
    assert embedded.exists() != transcribed.exists(), path
    rows = source_rows(embedded if embedded.exists() else transcribed)
    title = raw_row(rows[0])
    is_summary = '（総括）' in title
    water_table = '上下水道料金 請求書' in title
    waste_statement = '委託料金明細書' in title
    if '電気' in title:
        kind = 'electricity'
    elif '水道' in title:
        kind = 'water'
    else:
        assert waste_statement or re.sub(r'\s', '', title) == '請求書', title
        kind = 'waste'
    if water_table:
        issuer = rows[0][0]
    elif waste_statement:
        issuer = rows[1][1]
    else:
        _, issuer = next(row for row in rows if row[0].startswith('〒'))
    doc = {
        'file_name': path.name, 'document_type': kind, 'issuer': issuer,
        'status': 'success', 'review_reasons': [], 'records': [], 'totals': [],
        'evidence': {'issuer': evidence(issuer)},
    }
    if is_summary:
        doc['records'], doc['totals'] = parse_summary(rows)
        return doc
    record = new_record()
    assign_billing_date(record, rows)
    if kind == 'electricity':
        parse_electricity(rows, record)
    elif kind == 'waste':
        parse_waste(rows, record, waste_statement)
    elif water_table:
        parse_water_table(rows, record)
    else:
        parse_water_card(rows, record)
    doc['records'] = [record]
    return doc


def reason(doc, status, code, detail, field=None, record_index=None, related=()):
    doc['status'] = status
    item = {'code': code, 'detail': detail}
    if field is not None:
        item['field'] = field
    if record_index is not None:
        item['record_index'] = record_index
    if related:
        item['related_files'] = [f'{stem}.pdf' for stem in related]
    doc['review_reasons'].append(item)


def record_key(doc, record):
    return (doc['issuer'], record['customer_number'], record['site_name'],
            record['contract_number'], record['target_month'])


def check_amounts(doc):
    for index, record in enumerate(doc['records']):
        items = record['line_items']
        if not items:
            continue
        item_amount = sum(item['amount'] for item in items)
        if item_amount != record['billed_amount']:
            detail = f"1ページの加減算明細の合計は{item_amount:,}円、請求金額欄は{record['billed_amount']:,}円。"
            reason(doc, 'needs_review', 'inconsistent_values', detail, 'billed_amount', index)
    for total in doc['totals']:
        assert sum(r['billed_amount'] for r in doc['records']) == total['amount']
        assert sum(r['usage_amount'] for r in doc['records']) == total['usage_amount']


def reconcile(docs):
    def exclude(stem, detail, related, index=0):
        reason(docs[stem], 'out_of_scope', 'not_booked_cross_document', detail,
               record_index=index, related=related)

    def conflict(stem, detail, related, field, index=0):
        reason(docs[stem], 'needs_review', 'cross_document_conflict', detail, field, index, related)

    exclude('169c19dcc1',
            '1ページの総括表の3拠点は、同一月・同一契約の個別請求書3件と使用量・請求金額が一致する。各個別請求書で計上する。',
            ('3872a8dba2', 'a8ab4eaa3e', 'b9f2f0bc4b'), None)
    exclude('aabdb532c2',
            'いずみ本社の使用量1,312 kWh・57,638円は総括表の行と一致する。個別請求書のない拠点も含め、総括表で3拠点を一括計上する。',
            ('2390f0f65b',))
    exclude('5ae7507fd0',
            'いずみ第二工場の使用量12,460 kWh・378,826円は総括表の行と一致する。個別請求書のない拠点も含め、総括表で3拠点を一括計上する。',
            ('2390f0f65b',))
    west = 'あさひ西センター・契約MS-0090115の2025年10月分。同じ2,406 kWhについて、総括表は83,283円、個別請求書は85,263円。訂正・優先の指示がなく金額を確定できない。'
    conflict('af1745553b', west, ('2dbde10e28',), 'billed_amount', 1)
    conflict('2dbde10e28', west, ('af1745553b',), 'billed_amount')
    exclude('ee5a28e67a',
            '2025年9月12日付の訂正版に、同じ汐見町事務所の9月3日付請求書を破棄し、訂正版の金額53,948円で振り替える旨が印字されている。',
            ('6f26f6fc7e',))
    exclude('c04fb858ce',
            'あさひ南営業所の2025年11月4日付の原本。11月11日付の訂正版を経て11月19日付の再訂正版が両方の破棄を指示しており、再訂正版の63,577円を計上する。',
            ('1a33b0281a', 'ea1cbae065'))
    exclude('1a33b0281a',
            'あさひ南営業所の2025年11月11日付の訂正版。11月19日付の再訂正版に11月4日付と11月11日付の破棄指示があり、再訂正版の63,577円を計上する。',
            ('c04fb858ce', 'ea1cbae065'))
    exclude('3bc0fced4d',
            '2025年10月6日付の訂正版に、いずみ港町倉庫の9月24日発行分を無効とする記載がある。訂正版の47 m³・13,291円を計上する。',
            ('dc26b3049a', 'c882dd620b'))
    exclude('c882dd620b',
            '同じ2025年10月6日付訂正版のFAX写し。拠点・顧客番号・使用期間・47 m³・13,291円が一致し、埋め込みテキストのある訂正版で計上する。',
            ('dc26b3049a',))
    exclude('f4e4f1c537',
            '2025年10月27日付の訂正版に、みずほ台第二倉庫の10月16日発行分を無効とする記載がある。訂正版の47 m³・13,291円を計上する。',
            ('d257daec41',))
    exclude('4e346dccc1',
            'ひかり台第三クリニックの2025年7月分の写真とスキャンで、発行日、顧客番号、水栓番号、使用期間、66 m³および19,484円が一致する。鮮明なスキャンで計上する。',
            ('4e7da3151d',))
    exclude('9de53ba1ab',
            '港南第三工場の2025年11月7日付請求書のFAX写し。顧客番号、契約番号、使用期間、2,387 kWhおよび84,771円が一致し、埋め込みテキストのある請求書で計上する。',
            ('d0f51cbab1',))
    exclude('48ebc415b3',
            '請求書番号GF-1107-305の再発行。1ページに「内容は 2025年11月7日発行分と同一です。」と印字され、金額91,548円・収集量2,341.1 kgが一致するため、原本で計上する。',
            ('c6e13ffef3',))
    water = 'あさひ中央第二店・お客様番号000732266の2025年9月分。同日発行・同じ使用期間だが、一方は58 m³・17,232円、他方は85 m³・27,465円。両方に訂正・優先の記載がない。'
    for stem, other in [('47284789bc', '96febcef4a'), ('96febcef4a', '47284789bc')]:
        conflict(stem, water, (other,), 'usage_amount')
        conflict(stem, water, (other,), 'billed_amount')
    meter = 'あさひ東第二店・お客さま番号06-412-1185・水栓番号AS-25-1185の連続する使用期間で、10月分の「今回指針 22,810」と11月分の「前回指針 22,801」が不一致。訂正や精算の印字がなく、印字された使用水量と請求金額を保持して確認に回す。'
    conflict('d7a378fc05', meter, ('dc2b20e0ef',), 'usage_amount')
    conflict('dc2b20e0ef', meter, ('d7a378fc05',), 'usage_amount')


def verify(docs, source_paths):
    counts = Counter()
    grouped = defaultdict(list)
    for doc in docs.values():
        page_count = len(fitz.open(source_paths[doc['file_name']]))
        def verify_ev(ev):
            assert 1 <= ev['page'] <= page_count and ev['text'].strip()
        verify_ev(doc['evidence']['issuer'])
        assert bool(doc['review_reasons']) == (doc['status'] != 'success'), doc
        counts[(doc['status'], doc['document_type'])] += 1
        for i, record in enumerate(doc['records']):
            assert set(record['evidence']) == {key for key in FIELDS if record[key] is not None}
            for ev in record['evidence'].values():
                verify_ev(ev)
            for item in record['line_items']:
                verify_ev(item['evidence'])
            if doc['status'] == 'success':
                assert all(record[f] is not None for f in REQUIRED), (doc['file_name'], i)
            assert record['usage_start_date'] <= record['usage_end_date']
            grouped[record_key(doc, record)].append((doc['status'], doc['file_name']))
        for total in doc['totals']:
            verify_ev(total['evidence'])
        for entry in doc['review_reasons']:
            assert entry.get('record_index', 0) < len(doc['records'])
            for name in entry.get('related_files', []):
                assert name != doc['file_name'] and name in source_paths
    for key, copies in grouped.items():
        statuses = [status for status, _ in copies]
        assert statuses.count('success') <= 1, (key, copies)
        assert 'success' in statuses or 'needs_review' in statuses, (key, copies)
        if len(copies) > 1:
            print(key, copies)
    print(counts)
    print('records', Counter(r['status'] for r in docs.values() for _ in r['records']))
    print('line items', sum(len(r['line_items']) for d in docs.values() for r in d['records']))
    print('totals', sum(len(d['totals']) for d in docs.values()))


def main():
    paths = {p.name: p for p in sorted(Path('input').glob('*.pdf'))}
    docs = {}
    for path in paths.values():
        try:
            doc = document(path)
            check_amounts(doc)
            docs[path.stem] = doc
        except Exception as error:
            raise ValueError(f'Failed to parse {path.name}') from error
    reconcile(docs)
    results = {'schema_version': '1.0', 'documents': list(docs.values())}
    schema = json.loads(Path('spec/invoice_extraction.schema.json').read_text())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(results)
    assert {d['file_name'] for d in results['documents']} == paths.keys()
    verify(docs, paths)
    Path('output/results.json').write_text(json.dumps(results, ensure_ascii=False, indent=2) + '\n')


if __name__ == '__main__':
    main()
