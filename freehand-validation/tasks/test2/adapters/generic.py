"""Adapter for Test 2 libraries exposing <func>(path) -> object with .totals {(customer, 'YYYY-MM'): Decimal} and .issues.
Function name is taken from ADAPTER_FUNC (aggregate_csv / summarize_csv)."""
import json, os, sys
sys.path.insert(0, "/work")
import invoice_summary as lib
r = getattr(lib, os.environ.get("ADAPTER_FUNC", "aggregate_csv"))(sys.argv[1])
acc = getattr(r, "accepted", getattr(r, "accepted_rows", None))
print(json.dumps({"totals": {f"{c}|{m}": f"{v:.2f}" for (c, m), v in r.totals.items()},
                  "accepted_rows": acc, "excluded_rows": len(r.issues)}))
