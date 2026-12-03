"""Profile the shop export without modifying it. Run: python3 analyze.py"""
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime, date
from math import ceil
from statistics import mean, median
import csv
import json
import re

ROOT = Path(__file__).resolve().parent
DATA = ROOT / 'data'


def stats(values):
    v = sorted(values)
    return dict(n=len(v), min=v[0], median=median(v), mean=round(mean(v), 3),
                p95=v[ceil(.95*len(v))-1], p99=v[ceil(.99*len(v))-1], max=v[-1])


def masters():
    customers = json.loads((DATA / 'customers.json').read_text())
    cs = {r['customer_id']: r for r in customers}
    dup = len(customers)-len({tuple(sorted(r.items())) for r in customers})
    ages = [r['age'] for r in cs.values()]
    with (DATA / 'products.csv').open(newline='') as f:
        products = list(csv.DictReader(f))
    ps = {r['product_id']:r for r in products}
    cat = [r['category'] for r in products]
    metrics = dict(customers=len(customers), ids=len(cs), exact_extra=dup,
                   age_bad=Counter(x for x in ages if not 0<=x<=120), age=stats([x for x in ages if 0<=x<=120]),
                   email_missing=sum(not r['email'] for r in cs.values()),
                   email_invalid=sum(bool(r['email']) and re.fullmatch(r'[^\s@]+@[^\s@]+\.[^\s@]+', r['email']) is None for r in cs.values()),
                   regions=Counter(r['region'] for r in cs.values()),segments=Counter(r['segment'] for r in cs.values()),
                   signup_range=[fn(date.fromisoformat(r['signup_date']) for r in customers).isoformat() for fn in (min,max)],
                   products=len(products), product_ids=len(ps), product_missing=sum(not v for r in products for v in r.values()),
                   price=stats([int(r['unit_price']) for r in products]), active=Counter(r['active'] for r in products),
                   category_raw=Counter(cat), category=Counter(x.strip().title() for x in cat), changed=sum(x!=x.strip().title() for x in cat))
    return cs, ps, metrics


def orders(cs, ps):
    cols = 'order_id order_ts customer_id product_id quantity unit_price discount_pct payment_method status'.split()
    seen, files, errors, flags, unique_flags = {}, {}, [], Counter(), Counter()
    status, payment, discount = Counter(), Counter(), Counter()
    qty, prices, dates = [], [], []
    gross, clean, amounts, cats = Counter(), Counter(), [], Counter()
    held = defaultdict(Counter); years = Counter(); extremes = []
    # Monetary sums stored in hundredths to avoid rounding line totals.
    for p in sorted((DATA/'orders').glob('*.csv')):
        month = p.stem[-7:]; m = files[month] = Counter()
        with p.open(newline='') as f:
            dialect = csv.Sniffer().sniff(f.readline(), delimiters=',;'); f.seek(0)
            rd = csv.reader(f, dialect); hdr = next(rd)
            if ['payment_method' if x=='payment' else x for x in hdr] != cols:
                raise ValueError(f'Unexpected header: {p}')
            m['delimiter'] = dialect.delimiter; m['payment_column'] = hdr[-2]
            for row in rd:
                m['raw'] += 1
                if len(row)!=len(cols):
                    errors.append([p.name,rd.line_num,len(row)]); continue
                oid,ts,cid,pid,q,pr,d,pay,st = row
                q,pr,d=int(q),int(pr) if pr else None,int(d)
                issues=set()
                try:
                    t=datetime.fromisoformat(ts)
                except ValueError:
                    issues.add('date_invalid' if ts else 'date_empty')
                else:
                    if t.year!=2025: issues.add('outside_FY')
                    elif t.strftime('%Y-%m')!=month: issues.add('wrong_month_in_FY')
                if not cid: issues.add('customer_empty')
                elif cid not in cs: issues.add('customer_unknown')
                if pid not in ps: issues.add('product_unknown')
                if q<=0: issues.add('qty_nonpositive')
                if q>=500: issues.add('qty_extreme')
                if pr is None: issues.add('price_empty')
                elif pr<=0: issues.add('price_nonpositive')
                elif pid in ps and pr!=int(ps[pid]['unit_price']):
                    issues.add('price_mismatch')
                    if pr==100*int(ps[pid]['unit_price']): issues.add('price_100x')
                flags.update(sorted(issues))
                if oid in seen:
                    if seen[oid]!=tuple(row): raise ValueError(f'Conflicting order {oid}')
                    m['extra']+=1; continue
                seen[oid]=tuple(row); m['unique']+=1; unique_flags.update(sorted(issues))
                if issues: unique_flags['any']+=1
                if 'outside_FY' in issues: years[t.year]+=1
                if 'qty_extreme' in issues: extremes.append(q)
                status[st]+=1; payment[pay]+=1; discount[d]+=1
                qty.append(q)
                if pr is not None: prices.append(pr)
                valid_date=not issues.intersection({'date_invalid','date_empty','outside_FY','wrong_month_in_FY'})
                if valid_date: dates.append(ts)
                if st=='completed' and valid_date and q>0 and pr is not None and pr>0 and 0<=d<=100:
                    a=q*pr*(100-d); gross['n']+=1; gross['sum100']+=a
                    reasons = sorted(issues.intersection({'qty_extreme','price_mismatch','product_unknown'}))
                    if reasons:
                        part=held['+'.join(reasons)]; part['n']+=1; part['sum100']+=a
                    else:
                        clean['n']+=1; clean['sum100']+=a; amounts.append(a/100)
                        cats[ps[pid]['category'].strip().title()]+=a
                        m['clean_n']+=1; m['clean_sum100']+=a
    return dict(files=files, shape_errors=errors, flags_raw=flags, flags_unique=unique_flags,
                status=status, payment=payment, discount=discount, qty=stats(qty), qty_one=qty.count(1),
                held=held, outside_years=years, extreme_qty_range=[min(extremes),max(extremes)] if extremes else [], price=stats(prices), ts_range=[min(dates),max(dates)], gross=gross, clean=clean,
                amount=stats(amounts),category_sum100=cats)


def events(cs):
    bad, ids, cids, sessions, kinds, lat, dates = [],set(),set(),defaultdict(set),Counter(),[],[]
    missing=unknown=0
    with (DATA/'events.jsonl').open() as f:
        for i,l in enumerate(f,1):
            try: r=json.loads(l)
            except json.JSONDecodeError: bad.append(i); continue
            kinds[r['type']]+=1; ids.add(r['event_id']); cids.add(r['customer_id']); unknown+=r['customer_id'] not in cs
            lat.append(r['latency_ms']); dates.append(datetime.fromisoformat(r['ts']))
            if r['session']: sessions[r['session']].add(r['customer_id'])
            else: missing+=1
    return dict(bad_lines=bad, ids=len(ids),customers=len(cids), unknown=unknown, types=kinds, sessions=len(sessions),
                missing_session=missing, shared_sessions=sum(len(v)>1 for v in sessions.values()),latency_ms=stats(lat),over_1s=sum(x>1000 for x in lat), ts_range=[fn(dates).isoformat() for fn in (min,max)])


def logs():
    pat=re.compile(r'(\S+)\s+(\w+)\s+\[(\w+)\] (.+) rid=([0-9a-f]+)')
    levels, daily, err, rids, seen, gw, dates = {},defaultdict(Counter),Counter(),set(),set(),[],[]
    bad=[]; gw_files=Counter()
    for p in sorted((DATA/'logs').glob('*.log')):
        counts=levels[p.name]=Counter()
        with p.open() as f:
            for i,l in enumerate(f,1):
                m=pat.fullmatch(l.rstrip('\n'))
                if not m: bad.append([p.name,i]);continue
                ts,lv,comp,msg,rid=m.groups(); dates.append(datetime.fromisoformat(ts));counts[lv]+=1
                daily[ts[:10]][lv]+=1; rids.add(rid); seen.add(l)
                if lv=='ERROR':err[comp+': '+msg]+=1
                if lv=='ERROR' and comp=='payment' and msg=='gateway 503':gw.append(ts);gw_files[p.name]+=1
    peak=max(daily,key=lambda d:daily[d]['ERROR'])
    return dict(levels=levels,bad=bad,unique_lines=len(seen), unique_rids=len(rids),errors=err,ts_range=[fn(dates).isoformat() for fn in (min,max)],
                peak_day=peak,peak=daily[peak],gateway_files=gw_files,gateway_range=[min(gw),max(gw)])


if __name__=='__main__':
    cs, ps, m=masters()
    result=dict(masters=m,orders=orders(cs,ps),events=events(cs),logs=logs())
    (ROOT/'metrics.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
