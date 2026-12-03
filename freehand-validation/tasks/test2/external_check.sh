#!/usr/bin/env bash
# External checks of a Test 2 deliverable, run INSIDE the sandbox. Needs /work/.ext/{adapter.py,mutate.py,hidden_*}
# and EXT_SRC (space-separated library source files, relative to /work).
# Exit status: 0 only if every check passes. Fails on: agent's pytest failing, adapter error, hidden totals mismatch,
# wrong excluded count (or accepted count, when the library reports one), or a mutation run that cannot start.
# The mutation score itself is reported, not thresholded.
cd /work
fail=0
ng() { echo "FAIL: $*"; fail=$((fail + 1)); }

python3 -m pytest -q -p no:cacheprovider > /tmp/pytest.txt 2>&1
rc=$?
echo "agent tests (pytest): $(tail -1 /tmp/pytest.txt)"
[ "$rc" -eq 0 ] || ng "agent's pytest exited $rc"

for v in "" _int; do
  label=$([ -z "$v" ] && echo "decimal amounts" || echo "integer amounts")
  if ! python3 .ext/adapter.py ".ext/hidden_invoices$v.csv" > /tmp/got.json 2> /tmp/err.txt; then
    ng "hidden ($label): adapter failed: $(tail -1 /tmp/err.txt)"; continue
  fi
  V="$v" LABEL="$label" python3 - <<'PY'
import json, os, sys
v, label = os.environ["V"], os.environ["LABEL"]
got = json.load(open("/tmp/got.json")); exp = json.load(open(f"/work/.ext/hidden_expected{v}.json"))
bad = []
ok = got["totals"] == exp["totals"]
print(f"hidden ({label}) totals match: {ok}" + ("" if ok else f"\n  got={got['totals']}\n  exp={exp['totals']}"))
if not ok: bad.append("totals")
acc, exc = got.get("accepted_rows"), got.get("excluded_rows")
print(f"hidden ({label}) accepted/excluded: {acc} / {exc} (expected {exp['accepted_rows']} / {exp['excluded_rows']}; "
      "accepted is skipped when the library does not report it)")
if exc != exp["excluded_rows"]: bad.append("excluded count")
if acc is not None and acc != exp["accepted_rows"]: bad.append("accepted count")
for b in bad: print(f"FAIL: hidden ({label}): {b} differs")
sys.exit(1 if bad else 0)
PY
  [ $? -eq 0 ] || fail=$((fail + 1))
done

python3 .ext/mutate.py /work $EXT_SRC --max 300 > /tmp/mut.txt 2>&1
rc=$?
last=$(tail -1 /tmp/mut.txt)
echo "independent mutation: $last"
if [ "$rc" -ne 0 ] || ! python3 -c 'import json,sys; d=json.loads(sys.argv[1]); sys.exit("error" in d)' "$last" 2>/dev/null; then
  ng "mutation run did not complete (exit $rc)"
fi

echo "external checks: $([ "$fail" -eq 0 ] && echo PASS || echo "FAIL ($fail)")"
[ "$fail" -eq 0 ]
