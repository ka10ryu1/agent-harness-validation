"""Recount the Test 3 data directly from the files (independent of generate_data.py's bookkeeping)."""
import csv, json, sys
from collections import Counter
from datetime import datetime
from pathlib import Path

d = Path(sys.argv[1])
r = {}
cust = json.loads((d / "customers.json").read_text())
ids = Counter(c["customer_id"] for c in cust)
r["customers_records"] = len(cust)
r["customers_dup_ids"] = sum(v - 1 for v in ids.values() if v > 1)
r["customers_email_null_records"] = sum(c["email"] is None for c in cust)
r["customers_email_null_unique"] = len({c["customer_id"] for c in cust if c["email"] is None})
r["customers_invalid_age_unique"] = len({c["customer_id"] for c in cust if not 0 < c["age"] < 120})
prods = list(csv.DictReader(open(d / "products.csv")))
r["product_category_raw_values"] = len({p["category"] for p in prods})
pids = {p["product_id"] for p in prods}
cids = set(ids)
rows, bad_date, future, neg, ext, miss_c, miss_p, unk_c, unk_p, malformed = 0, 0, 0, 0, 0, 0, 0, 0, 0, 0
seen, dups = set(), 0
for f in sorted((d / "orders").glob("*.csv")):
    first = f.open().readline()
    delim = ";" if first.count(";") > first.count(",") else ","
    rd = csv.reader(f.open(), delimiter=delim); next(rd)
    for row in rd:
        if len(row) != 9: malformed += 1; continue
        rows += 1
        t = tuple(row)
        if t in seen: dups += 1; continue
        seen.add(t)
        oid, ts, c, p, q, up, *_ = row
        try:
            dt = datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
            if dt.year > 2025: future += 1
        except ValueError: bad_date += 1
        q = int(q)
        neg += q < 0; ext += q >= 500
        miss_c += c == ""; miss_p += up == ""
        unk_c += c != "" and c not in cids; unk_p += p not in pids
r.update(orders_rows=rows, orders_exact_dups=dups, orders_malformed=malformed, orders_bad_date=bad_date,
         orders_future=future, orders_neg_qty=neg, orders_qty_ge_500=ext, orders_missing_customer=miss_c,
         orders_missing_price=miss_p, orders_unknown_customer=unk_c, orders_unknown_product=unk_p)
broken = 0
for line in open(d / "events.jsonl"):
    try: json.loads(line)
    except json.JSONDecodeError: broken += 1
r["events_broken_lines"] = broken
lv = Counter(l.split()[1] for f in (d / "logs").glob("*.log") for l in open(f))
r["log_levels"] = dict(lv)
print(json.dumps(r, indent=1))
