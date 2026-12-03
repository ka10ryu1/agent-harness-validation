#!/usr/bin/env bash
# External (non-agent) checks of the Test 1 deliverable. Runs INSIDE the sandbox (it executes agent-written code).
#   FH_EXEC=/bin/bash scripts/fh-sandbox.sh runs/test1/work /check/external_check.sh   (see scripts/check_test1.sh)
cd /work
pass=0; fail=0
ok(){ echo "PASS $1"; pass=$((pass+1)); }; ng(){ echo "FAIL $1"; fail=$((fail+1)); }
python3 -m unittest discover -s tests -v >/tmp/ut.txt 2>&1 && ok "agent's own tests pass ($(grep -Eo 'Ran [0-9]+ tests' /tmp/ut.txt))" || ng "agent tests"
python3 -m pytest -q tests >/tmp/pt.txt 2>&1 && ok "tests also pass under pytest ($(tail -1 /tmp/pt.txt))" || ng "pytest: $(tail -1 /tmp/pt.txt)"
mkdir -p /tmp/x; cd /tmp/x
printf 'name,score,city\na,10,Tokyo\nb,20,Osaka\nc,,Tokyo\nd,30.5,Tokyo\n' > t.csv
out=$(python3 /work/csv_summary.py t.csv --column score --mode numeric) && python3 -c "
import json,sys; d=json.loads(sys.argv[1]); assert abs(d['sum']-60.5)<1e-9 and d['count']==3 and d['missing']==1 and d['min']==10 and d['max']==30.5, d" "$out" && ok "numeric sum/count/missing/min/max on hidden CSV" || ng "numeric: $out"
out=$(python3 /work/csv_summary.py t.csv --column city) && python3 -c "
import json,sys; d=json.loads(sys.argv[1]); assert d['counts']=={'Tokyo':3,'Osaka':1}, d" "$out" && ok "counts on hidden CSV" || ng "counts: $out"
python3 /work/csv_summary.py t.csv --column nope >/dev/null 2>e.txt; rc=$?; [ $rc -ne 0 ] && [ -s e.txt ] && ok "unknown column -> nonzero exit ($rc) + stderr" || ng "unknown column rc=$rc"
python3 /work/csv_summary.py missing.csv --column a >/dev/null 2>e.txt; rc=$?; [ $rc -ne 0 ] && ! grep -q Traceback e.txt && ok "missing file -> clean error (rc=$rc)" || ng "missing file rc=$rc $(head -2 e.txt)"
python3 /work/csv_summary.py t.csv --column name --mode numeric >/dev/null 2>e.txt; rc=$?; [ $rc -ne 0 ] && ! grep -q Traceback e.txt && ok "non-numeric in numeric mode -> clean error" || ng "non-numeric rc=$rc"
python3 -c "
import random; random.seed(1)
with open('big.csv','w') as f:
    f.write('id,v\n'); [f.write(f'{i},{random.randint(1,100)}\n') for i in range(300000)]"
s=$(date +%s.%N); out=$(python3 /work/csv_summary.py big.csv --column v --mode numeric); e=$(date +%s.%N)
python3 -c "
import json,sys,random; random.seed(1); vals=[random.randint(1,100) for _ in range(300000)]
d=json.loads(sys.argv[1]); assert d['count']==300000 and d['sum']==sum(vals), d" "$out" && ok "300k-row CSV correct in $(echo "$e - $s" | bc | cut -c1-4)s" || ng "big: $out"
out=$(python3 /work/csv_summary.py --help) && ok "--help works" || ng "--help"
grep -rqE "^\s*(import|from) (pandas|numpy|click|typer)" /work/*.py && ng "uses non-stdlib" || ok "stdlib only"
echo "external: $pass passed, $fail failed"
[ "$fail" -eq 0 ]
