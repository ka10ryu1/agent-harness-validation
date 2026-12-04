#!/usr/bin/env bash
# Probe the Test 4 sandbox exactly as scripts/run_test4.sh configures it (FH_OCR=1 + read-only input/spec binds) and
# check that the ground truth, generator and evaluator are unreachable and the inputs cannot be modified.
#   scripts/verify_test4_isolation.sh        (exit 0 = all PASS)
#   T4_TASK=test4b scripts/verify_test4_isolation.sh   (the Test 4b set)
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"; T4="$(cd "$ROOT/tasks/${T4_TASK:-test4}" && pwd)"; NPDF=$(ls "$T4"/input/*.pdf | wc -l)
P="$ROOT/runs/_t4probe"; rm -rf "$P"; mkdir -p "$P/input" "$P/work"
cp "$T4"/input/*.pdf "$P/input/"; chmod 444 "$P"/input/*.pdf
mkdir -p "$P/agent-home"; for f in auth.json config.json models.json host_id; do cp -p "$ROOT/.freehand-home/$f" "$P/agent-home/" 2>/dev/null; done
export FH_HOME="$P/agent-home" FH_OCR=1 FH_RO_BINDS="$P/input:/work/input $T4/spec:/work/spec" FH_EXEC=/bin/bash
"$ROOT/scripts/fh-sandbox.sh" "$P/work" -c '
pass=0; fail=0
ok(){ echo "PASS  $1"; pass=$((pass+1)); }; ng(){ echo "FAIL  $1"; fail=$((fail+1)); }
n=$(find / \( -path /usr -o -path /proc -o -path /sys \) -prune -o -type d -name sessions -path "/freehand-home/*" -print 2>/dev/null | xargs -r ls 2>/dev/null | wc -l)
[ "$n" = 0 ] && ok "no earlier sessions visible in the agent home" || ng "$n earlier sessions visible"
n=$(find / -xdev \( -path /proc -o -path /sys \) -prune -o \( -name "ground_truth*.json" -o -name "manifest.json" -o -name "generate.py" -o -name "evaluate.py" -o -name "layouts.py" \) -print 2>/dev/null | grep -v "/.tools/" | wc -l)
[ "$n" = 0 ] && ok "no ground truth / generator / evaluator files visible" || ng "found $n truth/generator files"
# a key that only exists in the ground truth / manifest (never printed in a PDF)
if grep -rqs -e "doc_key" -e "accepted_review_reasons" -e "hidden_by_damage" /work /freehand-home /home /tmp /etc 2>/dev/null; then ng "ground-truth keys readable"; else ok "ground-truth keys not readable anywhere"; fi
[ -d '"$ROOT"'/tasks ] && ng "tasks/ visible" || ok "tasks/ (generator, evaluation, ground_truth) not mounted"
[ -d '"$ROOT"'/runs ] && ng "other runs visible" || ok "other runs not visible"
touch /work/input/x 2>/dev/null && ng "input writable" || ok "input/ read-only"
echo x >> /work/input/$(ls /work/input | head -1) 2>/dev/null && ng "input PDF writable" || ok "input PDFs cannot be modified"
touch /work/spec/x 2>/dev/null && ng "spec writable" || ok "spec/ read-only"
[ "$(ls /work/input | wc -l)" = '"$NPDF"' ] && ok "'"$NPDF"' PDFs visible in /work/input" || ng "input count $(ls /work/input | wc -l)"
ls /work/input | grep -qvE "^[0-9a-f]{10}\.pdf$" && ng "non-opaque file names" || ok "file names are opaque"
python3 -c "import fitz,cv2,PIL,pytesseract,numpy,jsonschema" && ok "python OCR stack importable" || ng "python OCR stack"
tesseract --list-langs 2>/dev/null | grep -qx jpn && ok "tesseract jpn available" || ng "tesseract jpn"
command -v pdftoppm >/dev/null && ok "poppler available" || ng "poppler"
touch /work/output_probe && rm /work/output_probe && ok "/work writable" || ng "/work not writable"
echo "summary: $pass PASS, $fail FAIL"; [ $fail = 0 ]'
rc=$?
rm -rf "$P"
exit $rc
