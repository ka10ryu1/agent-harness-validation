"""Adapter for test2-codex-r2: module invoice_summary.py, summarize_csv(path) -> Summary(totals {(cust, 'YYYY-MM'): int yen}, issues)."""
import json, sys
sys.path.insert(0, "/work")
from invoice_summary import summarize_csv
r = summarize_csv(sys.argv[1])
print(json.dumps({"totals": {f"{c}|{m}": f"{v:.2f}" for (c, m), v in r.totals.items()},
                  "accepted_rows": None, "excluded_rows": len(r.issues)}))
