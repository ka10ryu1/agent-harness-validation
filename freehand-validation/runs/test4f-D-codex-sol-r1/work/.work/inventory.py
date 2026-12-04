from extract import *
def identity(d,r):
    return (d['issuer'],r['customer_number'],r['site_name'],r['contract_number'],r['target_month'])

def load():
    docs,meta=load_text()
    scans,scanned_meta=load_scans()
    assert docs.keys().isdisjoint(scans)
    docs.update(scans)
    meta.update(scanned_meta)
    return dict(sorted(docs.items())),dict(sorted(meta.items()))

if __name__=='__main__':
    docs,meta=load()
    index=defaultdict(list)
    for name,doc in docs.items():
        for i,r in enumerate(doc['records']):
            index[identity(doc,r)].append((name,i))
            if r['line_items'] and sum(l['amount'] for l in r['line_items'])!=r['billed_amount']:
                print('MISMATCH',name,r['billed_amount'],sum(l['amount'] for l in r['line_items']))
    print(f'{len(docs)} docs, {sum(len(a) for a in index.values())} records, {len(index)} distinct keys')
    for k,rows in index.items():
        if len(rows)>1 or any(meta[n]['template']=='multi' for n,i in rows):
            print(' / '.join(str(x) for x in k))
            for n,i in rows:
                r=docs[n]['records'][i]
                print('  ',n, i, meta[n]['invoice'], meta[n]['old'], r['usage_amount'], r['billed_amount'],r['billing_date'],r['usage_start_date'],r['usage_end_date'])
    print('--- old invoices ---')
    id_to_files=defaultdict(list)
    for n,a in meta.items():
        id_to_files[a['invoice']].append(n)
    for n,a in meta.items():
        if a['old']:
            print(n,a['invoice'],[(v,id_to_files[v]) for v in a['old']])
