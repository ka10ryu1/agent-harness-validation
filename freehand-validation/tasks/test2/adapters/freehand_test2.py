"""Adapter: run Freehand's Test 2 library on the hidden CSV and print normalized results."""
import json, sys
sys.path.insert(0, "/work")
from invoice_summary import aggregate_csv
r = aggregate_csv(sys.argv[1])
print(json.dumps({"totals": {f"{c}|{m}": f"{v:.2f}" for (c, m), v in r.totals.items()},
                  "accepted_rows": r.accepted, "excluded_rows": len(r.issues)}))
