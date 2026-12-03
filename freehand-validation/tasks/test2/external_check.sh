#!/usr/bin/env bash
# External checks of a Test 2 deliverable, run INSIDE the sandbox. Needs /work/.ext/{adapter.py,mutate.py,hidden_*}
# and EXT_SRC (space-separated library source files, relative to /work).
cd /work
python3 -m pytest -q -p no:cacheprovider 2>&1 | tail -1 | sed 's/^/agent tests (pytest): /'
for v in "" _int; do
  python3 .ext/adapter.py .ext/hidden_invoices$v.csv > /tmp/got.json 2>/tmp/err.txt || { echo "hidden$v: adapter failed: $(tail -1 /tmp/err.txt)"; continue; }
  V=$v python3 - <<'PY'
import json, os
v = os.environ["V"]
got = json.load(open("/tmp/got.json")); exp = json.load(open(f"/work/.ext/hidden_expected{v}.json"))
ok = got["totals"] == exp["totals"]
label = "decimal amounts" if not v else "integer amounts"
print(f"hidden ({label}) totals match: {ok}" + ("" if ok else f"\n  got={got['totals']}\n  exp={exp['totals']}"))
print(f"hidden ({label}) accepted/excluded: {got.get('accepted_rows')} / {got.get('excluded_rows')} (expected 6 / 7)")
PY
done
python3 .ext/mutate.py /work $EXT_SRC --max 300 | tail -1 | sed 's/^/independent mutation: /'
