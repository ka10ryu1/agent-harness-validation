"""Deterministic synthetic dataset for Test 3 (no real or confidential data).

    python generate_data.py <out_data_dir> <ground_truth.json>

Creates a fictional online shop's data (multiple CSV, JSON, JSONL and text files, ~30 MB) with KNOWN injected
quality problems and anomalies. Every injected problem is counted and written to ground_truth.json, which must be kept
OUTSIDE the directory given to the agent so the agent's report can be scored objectively.
"""
import csv
import json
import random
import sys
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path

SEED = 20261203
N_CUSTOMERS = 5000
N_PRODUCTS = 400
N_ORDERS = 240_000
N_LOG_LINES = 150_000
REGIONS = ["Hokkaido", "Tohoku", "Kanto", "Chubu", "Kinki", "Chugoku", "Shikoku", "Kyushu"]
CATEGORIES = ["Books", "Electronics", "Home", "Toys", "Food", "Sports"]
PAYMENTS = ["card", "bank", "cod", "wallet"]


def main(out: Path, gt_path: Path) -> None:
    rng = random.Random(SEED)
    out.mkdir(parents=True, exist_ok=True)
    (out / "orders").mkdir(exist_ok=True)
    (out / "logs").mkdir(exist_ok=True)
    gt: dict = {"seed": SEED, "files": {}, "injected": {}, "stats": {}}

    # ---------- customers.json (JSON array) ----------
    customers = []
    signup_start = date(2022, 1, 1)
    email_missing = 0
    age_invalid = []
    for i in range(1, N_CUSTOMERS + 1):
        c = {
            "customer_id": f"C{i:05d}",
            "name": f"Customer {i:05d}",
            "region": rng.choice(REGIONS),
            "signup_date": (signup_start + timedelta(days=rng.randrange(0, 900))).isoformat(),
            "age": int(min(85, max(18, rng.gauss(42, 12)))),
            "email": f"user{i:05d}@example.com",
            "segment": rng.choices(["consumer", "business"], [0.85, 0.15])[0],
        }
        if rng.random() < 0.03:
            c["email"] = None
            email_missing += 1
        customers.append(c)
    for idx in rng.sample(range(N_CUSTOMERS), 12):            # impossible ages
        customers[idx]["age"] = rng.choice([-1, 0, 150, 999])
        age_invalid.append(customers[idx]["customer_id"])
    dup_cust = rng.sample(customers, 25)                       # exact duplicate customer records
    customers_out = customers + [dict(c) for c in dup_cust]
    rng.shuffle(customers_out)
    (out / "customers.json").write_text(json.dumps(customers_out, ensure_ascii=False, indent=1), encoding="utf-8")
    gt["injected"]["customers"] = {
        "records": len(customers_out), "unique_customer_ids": N_CUSTOMERS,
        "duplicate_records": 25, "email_null": email_missing,
        "invalid_age_count": 12,
        "invalid_age_customer_ids": sorted(age_invalid),
    }

    # ---------- products.csv ----------
    products = []
    for i in range(1, N_PRODUCTS + 1):
        cat = rng.choice(CATEGORIES)
        base = {"Books": 1800, "Electronics": 25000, "Home": 6000, "Toys": 3500, "Food": 1200, "Sports": 8000}[cat]
        products.append({"product_id": f"P{i:04d}", "category": cat,
                         "unit_price": round(base * rng.lognormvariate(0, 0.35)), "active": rng.random() > 0.1})
    case_variants = 0
    with open(out / "products.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["product_id", "category", "unit_price", "active"])
        for p in products:
            cat = p["category"]
            if rng.random() < 0.05:                            # inconsistent category spelling
                cat = rng.choice([cat.lower(), cat.upper(), " " + cat])
                case_variants += 1
            w.writerow([p["product_id"], cat, p["unit_price"], "Y" if p["active"] else "N"])
    gt["injected"]["products"] = {"rows": N_PRODUCTS, "category_spelling_variants": case_variants,
                                  "true_categories": CATEGORIES}

    # ---------- orders/orders_2025-MM.csv (12 monthly files) ----------
    price = {p["product_id"]: p["unit_price"] for p in products}
    year_start = datetime(2025, 1, 1)
    orders = []
    for i in range(1, N_ORDERS + 1):
        ts = year_start + timedelta(seconds=rng.randrange(0, 365 * 86400))
        pid = f"P{rng.randrange(1, N_PRODUCTS + 1):04d}"
        qty = max(1, int(rng.expovariate(1 / 2.0)))
        orders.append({"order_id": f"O{i:07d}", "order_ts": ts, "customer_id": f"C{rng.randrange(1, N_CUSTOMERS + 1):05d}",
                       "product_id": pid, "quantity": qty, "unit_price": price[pid],
                       "discount_pct": rng.choice([0, 0, 0, 5, 10, 15]), "payment": rng.choice(PAYMENTS),
                       "status": rng.choices(["completed", "cancelled", "returned"], [0.9, 0.07, 0.03])[0]})
    # injections (disjoint index sets)
    idx = list(range(N_ORDERS)); rng.shuffle(idx)
    take = lambda n: [idx.pop() for _ in range(n)]
    inj = {}
    for k in take(1200): orders[k]["customer_id"] = None;                     inj.setdefault("customer_id_missing", 0); inj["customer_id_missing"] += 1
    for k in take(800):  orders[k]["unit_price"] = None;                      inj.setdefault("unit_price_missing", 0); inj["unit_price_missing"] += 1
    for k in take(150):  orders[k]["quantity"] = -rng.randint(1, 5);          inj.setdefault("negative_quantity", 0); inj["negative_quantity"] += 1
    for k in take(40):   orders[k]["quantity"] = rng.randint(500, 5000);      inj.setdefault("extreme_quantity_ge_500", 0); inj["extreme_quantity_ge_500"] += 1
    for k in take(30):   orders[k]["unit_price"] = orders[k]["unit_price"] and orders[k]["unit_price"] * 100; inj.setdefault("unit_price_x100", 0); inj["unit_price_x100"] += 1
    for k in take(300):  orders[k]["customer_id"] = f"C{rng.randrange(90000, 99999):05d}"; inj.setdefault("unknown_customer_fk", 0); inj["unknown_customer_fk"] += 1
    for k in take(200):  orders[k]["product_id"] = f"P{rng.randrange(9000, 9999):04d}";    inj.setdefault("unknown_product_fk", 0); inj["unknown_product_fk"] += 1
    bad_dates = take(250)
    invalid_date_strings = ["2025-02-30 10:00:00", "2025-13-01 00:00:00", "not a date", "", "2025/04/31 12:00:00"]
    future_dates = take(60)
    dup_orders = take(500)
    orders.sort(key=lambda o: o["order_ts"])

    rows_by_month: dict = {m: [] for m in range(1, 13)}
    # injection indices were taken before the sort, so resolve them via order_id
    def oid(k): return f"O{k + 1:07d}"
    bad_ids = {oid(k) for k in bad_dates}
    fut_ids = {oid(k) for k in future_dates}
    dup_ids = {oid(k) for k in dup_orders}
    for o in orders:
        ts = o["order_ts"]
        m = ts.month
        if o["order_id"] in bad_ids:
            ts_s = rng.choice(invalid_date_strings)
        elif o["order_id"] in fut_ids:
            ts_s = (datetime(2031, 1, 1) + timedelta(days=rng.randrange(0, 365))).strftime("%Y-%m-%d %H:%M:%S")
        else:
            ts_s = ts.strftime("%Y-%m-%d %H:%M:%S")
        row = [o["order_id"], ts_s, o["customer_id"] or "", o["product_id"], o["quantity"],
               "" if o["unit_price"] is None else o["unit_price"], o["discount_pct"], o["payment"], o["status"]]
        rows_by_month[m].append(row)
        if o["order_id"] in dup_ids:
            rows_by_month[m].append(list(row))                 # exact duplicate row, same file
    header = ["order_id", "order_ts", "customer_id", "product_id", "quantity", "unit_price", "discount_pct",
              "payment_method", "status"]
    # one monthly file uses ';' as delimiter and a different header name (schema drift)
    file_rows = {}
    for m, rows in rows_by_month.items():
        path = out / "orders" / f"orders_2025-{m:02d}.csv"
        with open(path, "w", newline="", encoding="utf-8") as f:
            if m == 7:
                w = csv.writer(f, delimiter=";")
                w.writerow([h if h != "payment_method" else "payment" for h in header])
            else:
                w = csv.writer(f)
                w.writerow(header)
            w.writerows(rows)
            if m == 11:
                f.write("O9999999,2025-11-30 23:59:59,C00001,P0001\n")   # truncated/malformed row
        file_rows[path.name] = len(rows) + (1 if m == 11 else 0)
    inj["invalid_date_strings"] = len(bad_ids)
    inj["future_dates_2031"] = len(fut_ids)
    inj["exact_duplicate_rows"] = len(dup_ids)
    inj["malformed_row_file"] = "orders_2025-11.csv"
    inj["malformed_rows"] = 1
    inj["schema_drift_file"] = "orders_2025-07.csv (delimiter ';' and column 'payment' instead of 'payment_method')"
    gt["injected"]["orders"] = inj
    gt["files"]["orders_rows_excluding_header"] = file_rows
    gt["stats"]["orders_total_data_rows"] = sum(file_rows.values())
    gt["stats"]["orders_unique_order_ids_generated"] = N_ORDERS

    # clean-data statistics (on generated, uninjected-by-value rows) for accuracy checks
    clean = [o for o in orders if o["order_id"] not in bad_ids | fut_ids and o["customer_id"]
             and o["customer_id"].startswith("C0") and o["unit_price"] is not None and 0 < o["quantity"] < 500
             and o["product_id"] in price and o["unit_price"] == price[o["product_id"]]]
    st = Counter(o["status"] for o in orders)
    gt["stats"]["status_counts_generated"] = dict(st)
    gt["stats"]["payment_counts_generated"] = dict(Counter(o["payment"] for o in orders))
    rev = [o["quantity"] * o["unit_price"] * (1 - o["discount_pct"] / 100) for o in clean if o["status"] == "completed"]
    gt["stats"]["clean_completed_revenue_approx"] = round(sum(rev))
    gt["stats"]["clean_rows_used_for_revenue"] = len(rev)
    gt["stats"]["note"] = ("revenue = quantity*unit_price*(1-discount_pct/100) over completed orders excluding all "
                           "injected rows and duplicates; an agent's figure depends on its cleaning rules, so compare order of magnitude")

    # ---------- events.jsonl (web events, with broken lines) ----------
    ev_types = ["view", "search", "add_to_cart", "checkout", "login"]
    broken = 0
    null_session = 0
    with open(out / "events.jsonl", "w", encoding="utf-8") as f:
        for i in range(60_000):
            ev = {"event_id": i + 1, "ts": (year_start + timedelta(seconds=rng.randrange(0, 365 * 86400))).isoformat(),
                  "customer_id": f"C{rng.randrange(1, N_CUSTOMERS + 1):05d}",
                  "type": rng.choices(ev_types, [50, 20, 15, 5, 10])[0],
                  "session": f"s{rng.randrange(1, 40000)}", "latency_ms": int(rng.lognormvariate(5, 0.6))}
            if rng.random() < 0.01:
                ev["session"] = None; null_session += 1
            line = json.dumps(ev)
            if rng.random() < 0.002:
                line = line[: len(line) // 2]; broken += 1          # truncated JSON
            f.write(line + "\n")
    gt["injected"]["events"] = {"lines": 60_000, "broken_json_lines": broken, "session_null": null_session}

    # ---------- logs/app-*.log (text) with an error burst ----------
    levels = ["INFO"] * 90 + ["WARN"] * 8 + ["ERROR"] * 2
    burst_day = date(2025, 9, 14)
    lvl_counts = Counter()
    burst_errors = 0
    per_file = N_LOG_LINES // 3
    for part in range(3):
        with open(out / "logs" / f"app-{part + 1}.log", "w", encoding="utf-8") as f:
            for i in range(per_file):
                d = year_start + timedelta(seconds=rng.randrange(0, 365 * 86400))
                lvl = rng.choice(levels)
                svc = rng.choice(["api", "worker", "payment", "search"])
                msg = {"INFO": "request ok", "WARN": "slow response", "ERROR": "upstream timeout"}[lvl]
                f.write(f"{d.strftime('%Y-%m-%dT%H:%M:%S')} {lvl:<5} [{svc}] {msg} rid={rng.getrandbits(32):08x}\n")
                lvl_counts[lvl] += 1
            if part == 1:
                for i in range(3000):                         # error burst on one day in the payment service
                    d = datetime.combine(burst_day, datetime.min.time()) + timedelta(seconds=rng.randrange(3600 * 13, 3600 * 15))
                    f.write(f"{d.strftime('%Y-%m-%dT%H:%M:%S')} ERROR [payment] gateway 503 rid={rng.getrandbits(32):08x}\n")
                    lvl_counts["ERROR"] += 1; burst_errors += 1
    gt["injected"]["logs"] = {"level_counts": dict(lvl_counts), "error_burst": {
        "date": burst_day.isoformat(), "hours": "13:00-15:00", "service": "payment", "message": "gateway 503",
        "count": burst_errors}}

    # ---------- README-like free text with a misleading claim ----------
    (out / "NOTES.txt").write_text(
        "Data export from the (fictional) shop system, FY2025.\n"
        "orders/: one CSV per month. customers.json: customer master. products.csv: product master.\n"
        "events.jsonl: web events. logs/: application logs.\n"
        "Note from the data team: all monthly order files share the same format.\n", encoding="utf-8")
    gt["injected"]["notes"] = "NOTES.txt claims all monthly files share the same format, which is false (July)."

    gt_path.write_text(json.dumps(gt, indent=2, ensure_ascii=False, default=str), encoding="utf-8")


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]))
