from collections import Counter
from itertools import combinations
from pathlib import Path

from jsonschema import Draft202012Validator

from inventory import *


def values(documents, ref):
    filename, index = ref
    return documents[filename]['records'][index]


def pair_fields(a, b):
    comparable = ('usage_amount','usage_unit','billed_amount','billing_date','usage_start_date','usage_end_date')
    changed = [key for key in comparable if a[key] is not None and b[key] is not None and a[key] != b[key]]

    def charges(record):
        return [(x['description'],x['amount']) for x in record['line_items']]

    if a['line_items'] and b['line_items'] and charges(a) != charges(b) and not changed:
        changed.append('line_items')
    return changed


def create_index(documents):
    index=defaultdict(list)
    for name,doc in documents.items():
        for i,r in enumerate(doc['records']):
            index[identity(doc,r)].append((name,i))
    return index


def reconcile(documents, metadata):
    index = create_index(documents)

    replacements = {}
    for refs in index.values():
        for old in refs:
            invoice = metadata[old[0]]['invoice']
            successors = [new for new in refs if old != new and invoice in metadata[new[0]]['old']]
            if successors:
                replacements[old] = successors

    conflicts = {}
    for key,refs in index.items():
        active = [ref for ref in refs if ref not in replacements]
        pairs = [(a,b,pair_fields(values(documents,a),values(documents,b))) for a,b in combinations(active,2)]
        mismatches = [(a,b,fields) for a,b,fields in pairs if fields]
        if mismatches:
            conflicts[key] = mismatches

    affected_docs = {ref[0] for pairs in conflicts.values() for a,b,_ in pairs for ref in (a,b)}
    partially_replaced = {n for n,i in replacements if len(documents[n]['records']) > 1}

    fax = {'529dcd5651.pdf','a04af42595.pdf','e10f61be2a.pdf'}
    def rank(ref):
        name,_ = ref
        file = metadata[name]
        full_summary = file['template']=='multi' and name not in affected_docs and name not in partially_replaced
        return (not full_summary,name in affected_docs or name in partially_replaced,file['template']=='web',file['medium']!='text',name in fax,name)

    decisions={}
    for key, refs in index.items():
        if key in conflicts:
            continue
        active = [ref for ref in refs if ref not in replacements]
        decisions[key] = min(active,key=rank)

    removed = defaultdict(set)
    logs = defaultdict(list)
    for key, refs in index.items():
        if key in conflicts:
            continue
        chosen = decisions[key]
        kept_file, _ = chosen
        for ref in refs:
            if ref == chosen:
                continue
            name,i = ref
            invoice = metadata[name]['invoice']
            kept_invoice = metadata[kept_file]['invoice']
            record = values(documents,ref)
            site, contract, target = record['site_name'],record['contract_number'],record['target_month']
            subject = f'{site}・{target}' + (f'（契約番号 {contract}）' if contract else '')
            if ref in replacements:
                successors = replacements[ref]
                referencing_files = ', '.join(new[0] for new in successors)
                wording=f'{subject}の請求書番号 {invoice} を、{referencing_files} の1ページ「旧請求書番号」が参照しているため、該当分を計上対象外とした。'
                if chosen not in successors:
                    wording+=f'訂正の連鎖をたどり、{kept_file}（{kept_invoice}）を採用した。'
                else:
                    wording+=f'{kept_file}（{kept_invoice}）を採用した。'
                related=[new[0] for new in successors]+[kept_file]
            else:
                if invoice and invoice == kept_invoice:
                    wording=f'{subject}の請求書番号 {invoice}、使用量、税込請求金額、請求日、利用期間、明細が {kept_file} と一致する同一請求書の写し。'
                elif metadata[name]['template']=='web':
                    wording=f'{subject}の使用量、税込請求金額、請求日、利用期間、明細が {kept_file} と一致するWeb明細。'
                else:
                    wording=f'{subject}の使用量、税込請求金額、請求日、利用期間が {kept_file} の対応行と一致する。'
                if name in affected_docs:
                    wording+=f'この一致行は {kept_file} で計上する。'
                else:
                    wording+=f'{kept_file} を計上対象とした。'
                related=[kept_file]
            logs[name].append((i,wording,related))
            if name in affected_docs:
                removed[name].add(i)

    for name,entries in logs.items():
        doc=documents[name]
        if name in affected_docs:
            continue
        if len(entries) == len(doc['records']):
            doc['status']='out_of_scope'
            for i,wording,related in entries:
                reason(doc,'not_booked_cross_document',wording,index=i,related=related)
        else:
            raise AssertionError(f'Unexpected partial overlap requiring a record selection: {name}')

    for key,pairs in conflicts.items():
        for left,right,fields in pairs:
            a=values(documents,left)
            b=values(documents,right)
            def present(field, value, unit):
                if field=='billed_amount':
                    return f'{value:,}円'
                if field=='usage_amount':
                    return f'{value:,} '+ {'m3':'m³'}.get(unit,unit)
                return str(value)
            labels={'billed_amount':'税込請求金額','usage_amount':'使用量','usage_unit':'使用量の単位',
                    'billing_date':'請求日','usage_start_date':'利用開始日','usage_end_date':'利用終了日','line_items':'料金明細'}
            for ref,other,record,alt in ((left,right,a,b),(right,left,b,a)):
                n,i = ref
                new_index=i-sum(j < i for j in removed.get(n, ()))
                invoice=metadata[n]['invoice']
                other_invoice=metadata[other[0]]['invoice']
                wording=f'{record["site_name"]}・{record["target_month"]}の同一請求。'
                if invoice==other_invoice:
                    wording+=f'同一の請求書番号 {invoice} が印字されている。'
                else:
                    wording+=f'この帳票の請求書番号は {invoice}、{other[0]} は {other_invoice}。'
                differences=[]
                for field in fields:
                    if field=='line_items':
                        differences.append('加算明細の項目または金額が相違')
                    else:
                        differences.append(f'{labels[field]}はこの帳票が {present(field,record[field],record["usage_unit"])}、相手方が {present(field,alt[field],alt["usage_unit"])}')
                wording+='。'.join(differences)+'。優先関係を示す印字を確認できず、計上を保留した。'
                if n in logs:
                    wording+=' '+' '.join(detail for _,detail,_ in logs[n])
                unique_on_hold = [
                    candidate['site_name']
                    for j,candidate in enumerate(documents[n]['records'])
                    if decisions.get(identity(documents[n],candidate)) == (n,j)
                ]
                if unique_on_hold:
                    wording+='同じ帳票にのみ記載された'+ '・'.join(unique_on_hold) +'の行も、帳票単位のステータスにより計上を保留した。'
                reason(documents[n],'cross_document_conflict',wording,
                       field='billed_amount' if 'billed_amount' in fields else fields[0],
                       index=new_index,related=[other[0]]+[f for _,_,files in logs.get(n, ()) for f in files])

    for name,indices in removed.items():
        documents[name]['records'] = [r for i,r in enumerate(documents[name]['records']) if i not in indices]

    return index,replacements,conflicts,decisions,logs,removed


def validate_source(documents, metadata):
    for name,d in documents.items():
        if not d['issuer']:
            reason(d,'missing_required_field','発行元の記載なし。',field='issuer')
        for i,r in enumerate(d['records']):
            for field in REQUIRED:
                if r[field] is not None:
                    continue
                if field == 'target_month':
                    start,end = r['usage_start_date'], r['usage_end_date']
                    if start and end and start[:7]==end[:7]:
                        a,b=date.fromisoformat(start), date.fromisoformat(end)
                        if a.day==1 and b.day==calendar.monthrange(b.year,b.month)[1]:
                            put(r,'target_month',start[:7],r['evidence']['usage_start_date']['text'])
                            continue
                    reason(d,'target_month_undeterminable','対象月の明記がなく、使用期間からも規定に従い確定できない。',
                           field=field,index=i)
                else:
                    reason(d,'missing_required_field','必須項目の印字なし。',field=field,index=i)
            if r['line_items']:
                subtotal=sum(x['amount'] for x in r['line_items'])
                if r['billed_amount'] is not None and subtotal != r['billed_amount']:
                    reason(d,'inconsistent_values',f'明細金額の和は {subtotal:,} 円、印字された税込請求金額は {r["billed_amount"]:,} 円。',
                           field='billed_amount',index=i)
        if metadata[name]['template'] == 'multi':
            assert len(d['totals'])==1
            for field in ('amount','usage_amount'):
                total=d['totals'][0][field]
                record_field='billed_amount' if field=='amount' else field
                if total != sum(r[record_field] for r in d['records']):
                    reason(d,'inconsistent_values',f'印字された集計行の {field} が拠点別の値の和と一致しない。',field=field)


def validate_output(result, originals):
    with open('spec/invoice_extraction.schema.json') as src:
        schema=json.load(src)
    Draft202012Validator.check_schema(schema)
    Draft202012Validator(schema).validate(result)
    docs = {d['file_name']:d for d in result['documents']}
    assert len(docs)==len(result['documents']) and docs.keys()==originals.keys()
    assert docs.keys()=={p.name for p in INPUT.glob('*.pdf')}
    booked=Counter()
    all_output_keys=set()
    for name,d in docs.items():
        pages=len(fitz.open(INPUT/name))
        assert (d['status']=='success') == (not d['review_reasons'])
        assert all(reason.get('record_index',-1)<len(d['records']) for reason in d['review_reasons'])
        assert all(other in docs and other!=name for reason in d['review_reasons'] for other in reason.get('related_files',[]))
        assert (d['issuer'] is None) == ('issuer' not in d['evidence'])
        assert d['totals']==originals[name]['totals']
        evidence_entries = list(d['evidence'].values())+[x['evidence'] for x in d['totals']]
        for r in d['records']:
            assert r in originals[name]['records']
            key=identity(d,r)
            all_output_keys.add(key)
            if d['status']=='success':
                assert all(r[k] is not None for k in REQUIRED)
                booked[key]+=1
            assert set(r['evidence'])=={key for key in FIELDS if r[key] is not None}
            evidence_entries += list(r['evidence'].values())+[x['evidence'] for x in r['line_items']]
        assert all(1<=v['page']<=pages and v['text'].strip() for v in evidence_entries)
    assert all(n==1 for n in booked.values())
    assert set(create_index(originals))==all_output_keys
    return booked
