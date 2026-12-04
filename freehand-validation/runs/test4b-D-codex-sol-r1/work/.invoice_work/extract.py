from calendar import monthrange
from datetime import date
from decimal import Decimal
from pathlib import Path
import json
import re

import fitz
from jsonschema import Draft202012Validator

work = Path('.invoice_work')
documents = []
record_fields = ('site_name', 'customer_number', 'contract_number', 'billing_date',
                 'usage_start_date', 'usage_end_date', 'target_month', 'usage_amount',
                 'usage_unit', 'billed_amount')
required_fields = ('site_name', 'customer_number', 'target_month', 'usage_amount', 'usage_unit', 'billed_amount')
unit_map = {'m³': 'm3', '㎥': 'm3', '㎏': 'kg'}
date_pattern = r'(令和)?(\d{1,4})(?:年|[./-])(\d{1,2})(?:月|[./-])(\d{1,2})(?:日)?'
month_pattern = r'(令和)?(\d{1,4})年(\d{1,2})月'
usage_pattern = r'([\d,.]+)\s*(kWh|m³|㎥|kg|㎏|t)'
currency_pattern = r'(-?[\d,]+)\s*(?:円|-)?$'

def evidence(page, text):
    return {'page': page, 'text': text.strip()}

def reason(doc, code, field, detail, index=None):
    doc['review_reasons'].append({'code': code, 'field': field, 'record_index': index, 'detail': detail})

def document(stem, kind, issuer):
    doc = {'file_name': stem + '.pdf', 'document_type': kind, 'issuer': issuer,
           'status': 'success', 'review_reasons': [], 'records': [], 'totals': [],
           'evidence': {'issuer': evidence(1, issuer)}}
    documents.append(doc)
    return doc

def record(doc):
    row = dict.fromkeys(record_fields)
    row.update(line_items=[], evidence={})
    doc['records'].append(row)
    return row

def set_value(row, key, value, page, source):
    row[key] = value
    row['evidence'][key] = evidence(page, source)

def set_label_value(row, key, source, page=1):
    value = source.split(maxsplit=1)[1]
    if key in ('customer_number', 'contract_number'):
        value = ''.join(value.split())
    set_value(row, key, value, page, source)

def number(raw):
    value = Decimal(raw.replace(',', ''))
    return int(value) if value == value.to_integral_value() else float(value)

def stamped_year(era, year):
    return int(year) + (2018 if era else 0)

def dates(source):
    return [date(stamped_year(era, year), int(month), int(day)) for era, year, month, day
            in re.findall(date_pattern, source)]

def set_bill_date(row, source, page=1):
    [value] = dates(source)
    set_value(row, 'billing_date', value.isoformat(), page, source)

def set_period(row, source, page=1):
    start, end = dates(source)
    set_value(row, 'usage_start_date', start.isoformat(), page, source)
    set_value(row, 'usage_end_date', end.isoformat(), page, source)

def set_month(row, source, page=1):
    [(era, year, month)] = re.findall(month_pattern, source)
    value = date(stamped_year(era, year), int(month), 1)
    set_value(row, 'target_month', value.strftime('%Y-%m'), page, source)

def set_usage(row, source, page=1):
    raw, unit = re.search(usage_pattern, source).groups()
    set_value(row, 'usage_amount', number(raw), page, source)
    set_value(row, 'usage_unit', unit_map.get(unit, unit), page, source)

def set_bill(row, source, page=1):
    set_value(row, 'billed_amount', number(re.search(currency_pattern, source).group(1)), page, source)

def from_fields(row, *, site, customer=None, contract=None, billed_on=None,
                period=None, month=None, usage=None, billed=None, page=1):
    for key, source in [('site_name', site), ('customer_number', customer), ('contract_number', contract)]:
        if source:
            set_label_value(row, key, source, page)
    for fn, source in [(set_bill_date, billed_on), (set_period, period),
                       (set_month, month), (set_usage, usage), (set_bill, billed)]:
        if source:
            fn(row, source, page)

def add_item(row, description, raw_amount, original, page, quantity=None, unit=None):
    item = {'description': description, 'amount': number(raw_amount)}
    if quantity is not None:
        item.update(quantity=number(quantity), quantity_unit=unit_map.get(unit, unit))
    item['evidence'] = evidence(page, original)
    row['line_items'].append(item)

def water_items(row, amounts, page=1):
    labels = ('水道料金 基本料金', '水道料金 従量料金',
              '下水道使用料 基本使用料', '下水道使用料 従量使用料')
    for label, raw in zip(labels, amounts.split(), strict=True):
        cells = raw.split('|')
        detail, amount = cells if len(cells) == 2 else ('', cells[0])
        original = ' '.join(filter(None, (label, detail, amount)))
        quantity = re.fullmatch(r'([\d,.]+)(m³|㎥)', detail)
        add_item(row, label, amount, original, page, *(quantity.groups() if quantity else ()))

def electricity_item(row, description, basis, amount, page, original=None):
    quantity = re.match(r'([\d,.]+)(kWh|kVA|kW|A)(?=×|$)', basis)
    add_item(row, description, amount, original or f'{description} {basis} {amount}', page,
             *(quantity.groups() if quantity else ()))

def electricity_items(row, bases, amounts, page=1, parens='（{}）'):
    labels = ['基本料金', *(f'電力量料金{parens.format(f"第{i}段階")}' for i in range(1, 4)),
              '燃料費調整額', '再エネ発電賦課金']
    for desc, basis, amount in zip(labels, bases.split(), amounts.split(), strict=True):
        electricity_item(row, desc, basis, amount, page)

def waste_items(row, raw_rows, page, labels=None):
    for raw in raw_rows.strip().splitlines():
        when, label, count, unit, price, amount = raw.strip().split('|')
        if labels:
            label = labels.get(label, label)
        original = ' '.join(filter(None, (when, label, count, unit, price, amount)))
        add_item(row, label, amount, original, page, count or None, unit or None)

def add_total(doc, label, amount, source, page, usage=None, unit=None):
    doc['totals'].append({'label': label, 'amount': number(amount),
                          'usage_amount': number(usage) if usage is not None else None,
                          'usage_unit': unit,
                          'evidence': evidence(page, source)})

def text_pages(stem):
    return (work / (stem + '.txt')).read_text().rstrip('\f').split('\f')

def spaced(line):
    return ' '.join(line.split())

def read_utility_items(row, text, page):
    for line in text.splitlines():
        cols = re.split(r'\s{2,}', line.strip())
        if len(cols) < 2:
            continue
        label, *middle, amount = cols
        if not re.match(r'^(基本料金|電力量料金|燃料費調整額|再エネ発電賦課金|消費税等（|水道料金 |下水道使用料 )', label):
            continue
        if middle and re.match(r'^(基本料金|電力量料金|燃料費調整額|再エネ発電賦課金|消費税等（)', label):
            electricity_item(row, label, middle[0], amount, page, spaced(line))
        else:
            quantity = re.fullmatch(r'([\d,.]+)(m³|㎥)', middle[0]) if middle else None
            add_item(row, label, amount, spaced(line), page, *(quantity.groups() if quantity else ()))

def read_waste_items(row, pages):
    for page, source in enumerate(pages, 1):
        for line in source.splitlines():
            cols = re.split(r'\s{2,}', line.strip())
            if re.match(r'^\d+/\d+$', cols[0]):
                _, description, count, unit, _, amount = cols
                add_item(row, description, amount, spaced(line), page, count, unit)
            elif cols[0].startswith('車両費'):
                description, count, unit, _, amount = cols
                add_item(row, description, amount, spaced(line), page, count, unit)
            elif cols[0].startswith('消費税'):
                description, _, amount = cols
                add_item(row, description, amount, spaced(line), page)

# テキスト付き帳票
doc = document('07f6e86c00', 'waste', 'エコサイクル産業株式会社')
row = record(doc)
from_fields(row, site='排出事業場 いずみ食品第二工場', customer='お客様番号 E-0120577',
            contract='契約番号 EC-2025-077', billed_on='請求日 2025年10月7日',
            period='収集期間 2025年9月1日～2025年9月30日', month='対象月 2025年9月分',
            billed='ご請求金額（税込） ¥847,347')
set_usage(row, '収集量合計 17,391 kg', 3)
read_waste_items(row, text_pages('07f6e86c00'))

doc = document('10d8a6cdd0', 'electricity', '東和電力サービス株式会社')
[page1] = text_pages('10d8a6cdd0')
header = next(spaced(line) for line in page1.splitlines() if '使用量(kWh)' in line)
for line in page1.splitlines():
    if not re.match(r'^\s*\d+\s{2,}\S+\s{2,}00988', line):
        continue
    _, site, customer, contract, _, _, _, usage, amount = re.split(r'\s{2,}', line.strip())
    row = record(doc)
    from_fields(row, site='拠点名 ' + site, customer='お客様番号 ' + customer,
                contract='契約番号 ' + contract, billed_on='ご請求日 2025年11月12日',
                period='ご使用期間 2025年10月1日～2025年10月31日（全拠点共通）', month='対象年月 2025年10月分')
    original = header + '\n' + spaced(line)
    for key, value in [('site_name', site), ('customer_number', customer), ('contract_number', contract),
                       ('usage_amount', number(usage)), ('usage_unit', 'kWh'), ('billed_amount', number(amount))]:
        set_value(row, key, value, 1, original)
add_total(doc, '合計', '2,163,340', '使用量(kWh) 請求金額(円)\n合計 66,813 2,163,340', 1, '66,813', 'kWh')

doc = document('4c271772a5', 'waste', '株式会社クリーンリンク環境')
row = record(doc)
from_fields(row, site='排出事業場 あさひ第二倉庫', customer='顧客コード C-000861',
            contract='契約番号 WC-2025-0533', billed_on='請求日 2025/10/24',
            period='収集期間 2025/09/16～2025/10/15', usage='収集量合計 1,767.7 kg',
            billed='ご請求金額（税込） ¥93,619')
read_waste_items(row, text_pages('4c271772a5'))
reason(doc, 'target_month_undeterminable', 'target_month',
       '1ページに請求対象年月の印字がなく、収集期間「2025/09/16～2025/10/15」は暦月の初日から末日までに一致しない。', 0)

doc = document('60411f1dc8', 'water', 'みずほ台市上下水道局')
row = record(doc)
from_fields(row, site='ご使用場所 みずほ台東倉庫', customer='お客さま番号 03-118-3307',
            billed_on='発行日 2025年12月16日', period='使用期間 2025年11月8日～2025年12月8日',
            month='請求月 2025年12月分', usage='使用水量 58 m³', billed='ご請求金額 17,232 円')
read_utility_items(row, text_pages('60411f1dc8')[0], 1)

doc = document('7ac3389d81', 'electricity', 'さくら電灯合同会社')
summary, *detail_pages = text_pages('7ac3389d81')
details_by_contract = {}
for page, section in enumerate(detail_pages, 2):
    for block in re.split(r'(?=ご使用場所：)', section)[1:]:
        match = re.search(r'契約番号\s+(TW-[\d-]+)', block)
        details_by_contract[match.group(1)] = (page, block)
for line in summary.splitlines():
    if not re.search(r'\bTW-\d+-\d+\b', line):
        continue
    site, customer, contract, usage, amount = re.split(r'\s{2,}', line.strip())
    page, block = details_by_contract[contract]
    row = record(doc)
    site_source, customer_source = re.split(r'\s{2,}', block.splitlines()[0].strip())
    set_value(row, 'site_name', site, page, site_source)
    set_value(row, 'customer_number', customer, page, customer_source)
    set_value(row, 'contract_number', contract, page, '契約番号 ' + contract)
    set_month(row, '対象年月 令和7年11月分')
    set_bill_date(row, 'ご請求日 令和7年12月10日')
    period_and_usage = next(spaced(l) for l in block.splitlines() if l.startswith('ご使用期間'))
    period, usage_source = period_and_usage.split(' ご使用量 ', 1)
    set_period(row, period, page)
    set_usage(row, 'ご使用量 ' + usage_source, page)
    set_bill(row, next(spaced(l) for l in block.splitlines() if l.startswith('拠点小計')), page)
    assert row['billed_amount'] == number(amount) and row['usage_amount'] == number(usage)
    read_utility_items(row, block, page)
add_total(doc, '総合計', '796,789', '使用量(kWh) 請求金額(円)\n総合計 26,783 796,789', 1, '26,783', 'kWh')

doc = document('a1991cedb1', 'water', '西海県いずみ広域水道企業団')
row = record(doc)
from_fields(row, site='施設名 いずみ南口店', customer='お客様番号 0211-52-0174',
            billed_on='請求日：2025年8月12日', period='使用期間 2025年7月4日 から 2025年8月3日 まで',
            month='対象 2025年8月', usage='使用水量 41 m³', billed='請求金額合計 11,473')
read_utility_items(row, text_pages('a1991cedb1')[0], 1)

doc = document('aea9278426', 'water', 'あさひ市水道部')
doc['status'] = 'out_of_scope'
reason(doc, 'bimonthly_billing', 'document_type',
       '1ページに「水道料金・下水道使用料のお知らせ（2か月分）」「隔月検針（2か月分）」および2か月ごとに請求する旨の印字がある。')

doc = document('b2bd35dca3', 'electricity', '東和電力サービス株式会社')
row = record(doc)
from_fields(row, site='ご使用場所 港北営業所', customer='お客様番号 0012560981',
            contract='契約番号 K-2201-07720', billed_on='請求日 2025年7月18日',
            period='ご使用期間 2025年6月12日 ～ 2025年7月11日', month='対象年月 2025年7月分',
            usage='ご使用量 902 kWh', billed='ご請求金額（税込） 42,319 円')
read_utility_items(row, text_pages('b2bd35dca3')[0], 1)

# 画像帳票の判読結果
doc = document('2be502e39a', 'electricity', '北陽エナジー株式会社')
row = record(doc)
from_fields(row, site='需要場所 いずみ第三工場', customer='顧客番号 00087455',
            contract='契約番号 HV-31-000917', billed_on='請求書発行日 令和7年9月10日',
            period='使用期間 令和7年8月1日～令和7年8月31日',
            month='令和7年8月分の電気料金を下記のとおりご請求申し上げます。',
            usage='合計使用電力量 74,210 kWh', billed='ご請求金額 ¥2,237,304-')
for desc, basis, amount in [
    ('基本料金', '260kW×1,820.00円×(185-98)/100', '411,684'),
    ('電力量料金', '74,210kWh×17.46円', '1,295,706'),
    ('燃料費調整額', '74,210kWh×+0.42円', '31,168'),
    ('再生可能エネルギー発電促進賦課金', '74,210kWh×3.98円', '295,355'),
    ('消費税等相当額', '10%', '203,391'),
]:
    electricity_item(row, desc, basis, amount, 1)

doc = document('5f4e997b4d', 'waste', 'グリーンフロー環境サービス株式会社')
row = record(doc)
from_fields(row, site='排出事業場 ひかり第三センター', customer='顧客コード G-008813',
            contract='契約番号 GF-2025-0733', billed_on='請求日 2025/12/05',
            period='収集期間 2025/11/01～2025/11/30', month='対象月 2025年11月分',
            billed='ご請求金額（税込） ¥334,964')
set_usage(row, '収集量合計 8,553.5 kg', 2)
labels = {'P': '廃プラスチック類 処分', 'G': '可燃ごみ 収集運搬', 'D': '段ボール 収集運搬'}
waste_items(row, '''
11/01|P|365.8|kg|48円/kg|17,558
11/02|G|255|kg|34円/kg|8,670
11/05|G|316.1|kg|34円/kg|10,747
11/06|D|325|kg|15円/kg|4,875
11/06|G|590.4|kg|34円/kg|20,073
11/08|D|339.2|kg|15円/kg|5,088
11/08|P|122|kg|48円/kg|5,856
11/10|D|57|kg|15円/kg|855
11/10|G|575.6|kg|34円/kg|19,570
11/12|G|312|kg|34円/kg|10,608
11/12|D|332.5|kg|15円/kg|4,987
11/13|G|347|kg|34円/kg|11,798
11/13|P|406.1|kg|48円/kg|19,492
11/14|D|367.6|kg|15円/kg|5,514
11/14|G|312.4|kg|34円/kg|10,621
11/15|G|224|kg|34円/kg|7,616
11/18|P|220.8|kg|48円/kg|10,598
''', 1, labels)
waste_items(row, '''
11/18|G|217.1|kg|34円/kg|7,381
11/19|P|220.8|kg|48円/kg|10,598
11/19|G|269|kg|34円/kg|9,146
11/20|P|454|kg|48円/kg|21,792
11/21|D|148|kg|15円/kg|2,220
11/22|P|379|kg|48円/kg|18,192
11/23|G|585|kg|34円/kg|19,890
11/25|G|473|kg|34円/kg|16,082
11/27|D|339.1|kg|15円/kg|5,086
|車両費（4t車）|2|回|9,800円|19,600
|消費税（10%）|||10%|30,451
''', 2, labels)

doc = document('6549b42deb', 'water', '西海県いずみ広域水道企業団')
row = record(doc)
from_fields(row, site='ご使用場所 ひかり台第二クリニック', customer='お客さま番号 0233-18-9156',
            billed_on='発行日 2025年11月6日', period='使用期間 2025年9月26日～2025年10月27日',
            month='請求月 2025年10月分', usage='使用水量 36 m³', billed='ご請求金額 9,178 円')
water_items(row, '1,170 4,108 560 3,340')

doc = document('6976866b1a', 'waste', '株式会社クリーンリンク環境')
for site, usage, net, tax, bill, details in [
    ('本社事務所', '1,954.2', '71,156', '7,115', '78,271', '''
10/14|可燃ごみ|861.9|kg|40円/kg|34,476
10/16|資源ごみ（段ボール）|250.4|kg|12円/kg|3,004
10/17|可燃ごみ|841.9|kg|40円/kg|33,676'''),
    ('西倉庫', '1,151.2', '37,586', '3,758', '41,344', '''
10/03|可燃ごみ|200|kg|40円/kg|8,000
10/12|資源ごみ（段ボール）|302.2|kg|12円/kg|3,626
10/28|可燃ごみ|649|kg|40円/kg|25,960'''),
    ('港南第二工場', '1,726', '47,015', '4,701', '51,716', '''
10/01|可燃ごみ|663|kg|40円/kg|26,520
10/16|資源ごみ（段ボール）|786.6|kg|12円/kg|9,439
10/24|可燃ごみ|276.4|kg|40円/kg|11,056'''),
]:
    row = record(doc)
    from_fields(row, site='排出拠点 ' + site, customer='お客様番号 C-003318',
                contract='契約番号 WC-2025-0261', billed_on='請求日 2025/11/05',
                period='収集期間 2025/10/01～2025/10/31', month='対象年月 2025年10月分')
    original = f'排出拠点 収集量(kg) 税抜金額 消費税 税込金額\n{site} {usage} {net} {tax} {bill}'
    set_value(row, 'usage_amount', number(usage), 1, original)
    set_value(row, 'usage_unit', 'kg', 1, original)
    set_value(row, 'billed_amount', number(bill), 2, f'【{site}】\n拠点計（税込） {bill}')
    waste_items(row, details + f'\n|消費税（10%）|||10%|{tax}', 2)
add_total(doc, '合計', '171,331', '収集量(kg) 税込金額\n合計 4,831.4 171,331', 1, '4,831.4', 'kg')

doc = document('7a02cc0356', 'water', 'あさひ市水道部')
for page, (site, customer, usage, subtotal, amounts) in enumerate([
    ('ひかり駅前店', '05-220-1187', '31', '7,663', '1,170 3,293 560 2,640'),
    ('ひかり駅前2号店', '05-220-1178', '44', '12,382', '1,950 5,412 560 4,460'),
    ('ひかり駅前店 別館', '05-202-1187', '18', '3,854', '1,170 1,244 560 880'),
], 1):
    row = record(doc)
    from_fields(row, site='ご使用場所 ' + site, customer='お客さま番号 ' + customer,
                billed_on='発行日 令和7年9月8日', period='使用期間 令和7年7月29日～令和7年8月27日',
                month='請求月 令和7年8月分', usage=f'使用水量 {usage}m³',
                billed='小計（この水栓） ' + subtotal, page=page)
    water_items(row, amounts, page)
add_total(doc, '合計請求金額（3栓）', '23,899', '合計請求金額（3栓） 23,899 円', 3)

doc = document('9b42ddfd8c', 'electricity', 'みなと新電力株式会社')
row = record(doc)
from_fields(row, site='ご利用場所 あさひ西営業所', contract='ご契約番号 MS-0071824',
            billed_on='ご請求日 2025年11月25日', period='ご利用期間 2025年10月22日 - 2025年11月20日',
            month='2025年11月ご利用分', usage='ご使用量 468 kWh', billed='今月のご請求金額 19,485 円')
electricity_items(row, '50A 120kWh×29.80円 180kWh×36.40円 168kWh×40.49円 468kWh×-1.85円 468kWh×3.98円',
                  '1,558 3,576 6,552 6,802 -865 1,862')
reason(doc, 'illegible_value', 'customer_number',
       '1ページの「お客さま番号」欄の番号が「経理へ回付」の付箋で覆われている。同じ番号を確認できる別の印字箇所がない。', 0)

doc = document('a3b3452044', 'water', '西海県いずみ広域水道企業団')
row = record(doc)
from_fields(row, site='ご使用場所 いずみ北口ビル', customer='お客さま番号 0207-61-3352',
            billed_on='発行日 令和7年10月6日', period='使用期間 令和7年8月27日～令和7年9月25日',
            month='請求月 令和7年9月分', usage='使用水量 73 m³', billed='ご請求金額 22,917 円')
water_items(row, '1,950 11,082 560 9,325')

doc = document('b146ec4861', 'waste', 'エコサイクル産業株式会社')
row = record(doc)
from_fields(row, site='排出場所 いずみ配送第二センター', customer='お客様番号 E-0093318',
            contract='契約番号 EC-2024-207', billed_on='発行日 2025.07.07',
            period='収集期間 2025.06.01-2025.06.30', month='対象年月 2025年6月',
            usage='総重量 2,486.1 kg', billed='ご請求額(税込) 137,270 円')
waste_items(row, '''
6/01|一般廃棄物（可燃）|279|kg|36円/kg|10,044
6/05|一般廃棄物（不燃）|653.1|kg|61円/kg|39,839
6/14|一般廃棄物（可燃）|315.4|kg|36円/kg|11,354
6/18|一般廃棄物（不燃）|758.6|kg|61円/kg|46,274
6/20|一般廃棄物（可燃）|480|kg|36円/kg|17,280
|消費税（10%）|||10%|12,479
''', 1)

doc = document('b8c0d709ce', 'electricity', '東和電力サービス株式会社')
row = record(doc)
from_fields(row, site='ご使用場所 みなと第二倉庫', customer='お客様番号 0012773041',
            contract='契約番号 K-2201-11308', billed_on='請求日 令和8年1月20日',
            period='ご使用期間 令和7年12月12日 ～ 令和8年1月13日', month='対象年月 令和8年1月分',
            usage='ご使用量 1,468 kWh', billed='ご請求金額（税込） 64,547 円')
electricity_items(row, '15kVA 120kWh×29.80円 180kWh×36.40円 1168kWh×40.49円 1468kWh×-2.31円 1468kWh×3.98円',
                  '4,676 3,576 6,552 47,292 -3,391 5,842')

doc = document('ba11a426e5', 'electricity', '北陽エナジー株式会社')
row = record(doc)
from_fields(row, site='ご使用場所 いずみ東営業所', customer='お客様番号 0031288417',
            contract='契約番号 HY-0072-305', billed_on='請求日 2025年10月17日',
            period='ご使用期間 2025年9月9日 ～ 2025年10月8日', month='対象年月 2025年10月分',
            usage='ご使用量 733 kWh', billed='合計 34,089')
electricity_items(row, '10kVA 120kWh×29.80円 180kWh×36.40円 433kWh×40.49円 733kWh×+0.54円 733kWh×3.98円',
                  '3,117 3,576 6,552 17,532 395 2,917')

doc = document('d766143820', 'waste', '株式会社クリーンリンク環境')
row = record(doc)
from_fields(row, site='排出事業場 みなと第五倉庫', customer='顧客コード C-000744',
            contract='契約番号 WC-2025-0412', billed_on='請求日 2025年9月4日',
            period='作業期間 2025年8月1日～2025年8月31日', month='対象月 2025年8月分',
            usage='収集量合計 3,927.4 kg', billed='合計 192,350')
labels = {'G': '可燃ごみ 収集運搬・処分', 'C': '缶・びん 収集運搬'}
waste_items(row, '''
8/03|G|854|kg|38円/kg|32,452
8/07|C|785.5|kg|45円/kg|35,347
8/16|G|784|kg|38円/kg|29,792
8/17|C|869.4|kg|45円/kg|39,123
8/21|G|486|kg|38円/kg|18,468
8/25|C|148.5|kg|45円/kg|6,682
|車両費（2t車）|2|回|6,500円|13,000
|消費税（10%）|||10%|17,486
''', 1, labels)

doc = document('fca3b6af15', 'water', 'みずほ台市上下水道局')
table = '''
1 みずほ台駅前店 05-329-4632 M-13-6249 13mm 32,979 33,001 22 4,626
2 みずほ台東口店 05-384-8279 M-13-9242 13mm 9,602 9,650 48 12,504
3 緑町店 05-366-5774 M-40-6612 40mm 6,547 6,742 195 73,305
4 南町店 05-352-1490 M-20-1076 20mm 7,597 7,679 82 25,548
5 北町店 05-393-6432 M-13-8137 13mm 11,390 11,449 59 16,521
6 中央通り店 05-377-3055 M-13-4955 13mm 38,922 38,995 73 21,827
7 市役所前店 05-377-2998 M-25-8502 25mm 47,929 47,968 39 10,867
8 みずほ台西店 05-338-3387 M-20-2346 20mm 31,976 32,054 78 24,032
9 緑町第二店 05-328-5897 M-20-6856 20mm 51,091 51,143 52 14,178
10 台町店 05-369-9381 M-20-1950 20mm 17,083 17,099 16 3,378
11 栄町店 05-360-0891 M-20-5856 20mm 4,842 4,919 77 23,653
12 本町店 05-349-6327 M-13-0663 13mm 58,399 58,430 31 7,353
13 港南店 05-384-9061 M-40-4881 40mm 23,118 23,291 173 64,967
14 汐見町店 05-323-5215 M-13-9400 13mm 2,761 2,773 12 2,116
15 あさひ中央店 05-388-7575 M-20-1407 20mm 29,405 29,475 70 21,000
16 あさひ東店 05-349-4865 M-25-6768 25mm 53,852 53,866 14 3,682
17 流通団地店 05-309-4936 M-13-1077 13mm 27,436 27,508 72 21,448
18 工業団地店 05-302-6603 M-25-1936 25mm 46,455 46,500 45 12,685
19 みずほ台北店 05-335-0230 M-40-6533 40mm 35,166 35,332 166 62,314
20 南町第二店 05-312-4604 M-20-9913 20mm 47,919 48,000 81 25,169
21 駅南店 05-308-9564 M-20-5910 20mm 53,326 53,380 54 14,936
22 公園通り店 05-393-8510 M-20-0833 20mm 59,418 59,471 53 14,557
'''
header = 'No. 施設名 お客さま番号 水栓番号 口径 前回指針 今回指針 使用水量(m³) 請求金額(円)'
for line in table.strip().splitlines():
    index, site, customer, _, _, _, _, usage, amount = line.split()
    page = 1 if int(index) <= 12 else 2
    original = header + '\n' + line
    row = record(doc)
    set_bill_date(row, '発行日 令和7年7月18日')
    set_month(row, '請求月 令和7年7月分')
    set_period(row, 'ご使用期間 令和7年6月10日～令和7年7月9日（全拠点共通）')
    for key, value in [('site_name', site), ('customer_number', customer), ('usage_amount', number(usage)),
                       ('usage_unit', 'm3'), ('billed_amount', number(amount))]:
        set_value(row, key, value, page, original)
add_total(doc, '頁計（このページ）', '237,792',
          '使用水量(m³) 請求金額(円)\n頁計（このページ） 772 237,792', 1, '772', 'm3')
add_total(doc, '合計（22栓）', '480,666',
          '使用水量(m³) 請求金額(円)\n合計（22栓） 1,512 480,666', 2, '1,512', 'm3')

# 業務ルールと構造の検証
def verify_and_write():
    files = {p.name: p for p in Path('input').glob('*.pdf')}
    assert sorted(files) == sorted(doc['file_name'] for doc in documents)
    for doc in documents:
        with fitz.open(files[doc['file_name']]) as pdf:
            pages = len(pdf)
        for field_evidence in doc['evidence'].values():
            assert 1 <= field_evidence['page'] <= pages
        for i, row in enumerate(doc['records']):
            if row['target_month'] is None and row['usage_start_date'] and row['usage_end_date']:
                start = date.fromisoformat(row['usage_start_date'])
                end = date.fromisoformat(row['usage_end_date'])
                if start.day == 1 and (start.year, start.month) == (end.year, end.month) and end.day == monthrange(end.year, end.month)[1]:
                    source = row['evidence']['usage_start_date']
                    set_value(row, 'target_month', start.strftime('%Y-%m'), source['page'], source['text'])
            for field in required_fields:
                if row[field] is None and not any(r['field'] == field and r['record_index'] == i for r in doc['review_reasons']):
                    reason(doc, 'target_month_undeterminable' if field == 'target_month' else 'missing_required_field',
                           field, f'{field} の印字がない。', i)
            assert set(row['evidence']) == {k for k in record_fields if row[k] is not None}
            if row['usage_start_date'] and row['usage_end_date']:
                assert row['usage_start_date'] <= row['usage_end_date']
            if row['line_items'] and row['billed_amount'] is not None:
                line_sum = sum(item['amount'] for item in row['line_items'])
                if line_sum != row['billed_amount']:
                    reason(doc, 'inconsistent_values', 'billed_amount',
                           f'{row["evidence"]["billed_amount"]["page"]}ページの印字明細の合計 {line_sum:,} 円と印字請求金額 {row["billed_amount"]:,} 円が一致しない。', i)
            for field_evidence in [*row['evidence'].values(), *(item['evidence'] for item in row['line_items'])]:
                assert 1 <= field_evidence['page'] <= pages
        for total in doc['totals']:
            page = total['evidence']['page']
            assert 1 <= page <= pages
            scope = [r for r in doc['records'] if r['evidence']['billed_amount']['page'] == page] if total['label'].startswith('頁計') else doc['records']
            if total['amount'] is not None and all(r['billed_amount'] is not None for r in scope):
                record_sum = sum(r['billed_amount'] for r in scope)
                if total['amount'] != record_sum:
                    reason(doc, 'inconsistent_values', 'totals',
                           f'{page}ページの「{total["label"]}」の印字金額 {total["amount"]:,} 円と該当レコードの金額の合計 {record_sum:,} 円が一致しない。')
            if total['usage_amount'] is not None and all(r['usage_unit'] == total['usage_unit'] and r['usage_amount'] is not None for r in scope):
                record_sum = sum(Decimal(str(r['usage_amount'])) for r in scope)
                if Decimal(str(total['usage_amount'])) != record_sum:
                    reason(doc, 'inconsistent_values', 'totals',
                           f'{page}ページの「{total["label"]}」の印字使用量 {total["usage_amount"]:,} と該当レコードの使用量の合計 {record_sum:,} が一致しない。')
        if doc['review_reasons'] and doc['status'] != 'out_of_scope':
            doc['status'] = 'needs_review'
        for entry in doc['review_reasons']:
            index = entry['record_index']
            assert index is None or 0 <= index < len(doc['records'])
    result = {'schema_version': '1.0', 'documents': sorted(documents, key=lambda d: d['file_name'])}
    schema = json.loads(Path('spec/invoice_extraction.schema.json').read_text())
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(result)
    Path('output/results.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')

if __name__ == '__main__':
    verify_and_write()
