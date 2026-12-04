#!/usr/bin/env bash
# Test 4 (AI-OCR): run the agent on a selection of the synthetic invoices, then evaluate externally.
#   scripts/run_test4.sh <run-name> <doc-keys|all> [freehand|codex] [model] [effort] [timeout-min]
#     doc-keys: comma-separated generator keys, e.g. V1,S2,M4,H2,B1 (see tasks/test4/README.md), or "all"
#   T4_TASK=test4b scripts/run_test4.sh ...   runs the harder Test 4b set (tasks/test4b; same prompt, rules and schema)
#
# Isolation (scripts/fh-sandbox.sh): the agent sees ONLY runs/<run>/work as /work, with
#   /work/input  <- runs/<run>/input   (copies of the selected PDFs, READ-ONLY bind)
#   /work/spec   <- tasks/<task>/spec  (JSON Schema + business rules, READ-ONLY bind; test4b/spec -> test4/spec)
#   FH_OCR=1     Poppler / Tesseract(jpn) / PyMuPDF / Pillow / OpenCV, read-only
# Never mounted: tasks/<task>/{ground_truth,generator,evaluation}, other runs, the repository.
# A new session is started for every run (no -c / --resume / --fork).
set -uo pipefail
[ $# -ge 2 ] || { echo "usage: $0 <run-name> <doc-keys|all> [freehand|codex] [model] [effort] [timeout-min]" >&2; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="$1"; SEL="$2"; AGENT="${3:-freehand}"; MODEL="${4:-gpt-6.2-astra}"; EFFORT="${5:-high}"; TMIN="${6:-90}"
RUN="$ROOT/runs/$NAME"; T4="$ROOT/tasks/${T4_TASK:-test4}"; GPY="$ROOT/.tools/gen-venv/bin/python"
[ -e "$RUN" ] && { echo "refusing: runs/$NAME already exists; choose a new run name" >&2; exit 2; }
mkdir -p "$RUN/input" "$RUN/work/output"
# stage the selected PDFs (the agent sees opaque file names only; the key -> file map stays on the host)
"$GPY" -I - "$T4" "$RUN" "$SEL" <<'EOF' || { rm -rf "$RUN"; exit 2; }   # refused before the agent runs: leave no run directory
import json, shutil, sys
from pathlib import Path
t4, run, sel = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3]
man = json.loads((t4 / "ground_truth/manifest.json").read_text())
keys = [m["doc_key"] for m in man] if sel == "all" else sel.split(",")
by = {m["doc_key"]: m for m in man}
bad = [k for k in keys if k not in by]
if bad: sys.exit(f"unknown doc keys: {bad}")
# claim-scored tasks (Test 4d and later): a claim's truth depends on all of its documents, so refuse a selection that
# holds only some of them before the agent runs (the evaluator rejects it too)
gt = json.loads((t4 / "ground_truth/ground_truth.json").read_text())
sel_files = {by[k]["file_name"] for k in keys}
part = [c["claim_id"] for c in gt.get("claims", [])
        if sel_files & {x["file_name"] for x in c["files"]} and not {x["file_name"] for x in c["files"]} <= sel_files]
if part:
    miss = sorted({x["doc_key"] for c in gt["claims"] if c["claim_id"] in part for x in c["files"]} - set(keys))
    sys.exit(f"the selection holds only some documents of claims {part}; add {miss} or select all")
for k in keys:
    shutil.copy(t4 / "input" / by[k]["file_name"], run / "input" / by[k]["file_name"])
    (run / "input" / by[k]["file_name"]).chmod(0o444)
(run / "input_files.txt").write_text("".join(f"{by[k]['file_name']}\t{k}\n" for k in keys))
print(f"staged {len(keys)} PDFs: {','.join(keys)}", file=sys.stderr)
EOF
export FH_OCR=1 FH_RO_BINDS="$RUN/input:/work/input $T4/spec:/work/spec"
# A FRESH agent home per run: only the sign-in and settings are copied, so earlier sessions, transcripts, prompt
# history, traces (Freehand) or thread history / memories (Codex) of previous runs are not visible to this run.
# Runs must be sequential: a refreshed (rotated) token is copied back to the master home afterwards.
AH="$RUN/agent-home"; mkdir -p "$AH"; chmod 700 "$AH"
if [ "$AGENT" = codex ]; then MASTER="$ROOT/.codex-home"; FILES="auth.json installation_id config.toml"
else MASTER="$ROOT/.freehand-home"; FILES="auth.json config.json models.json host_id"; fi
for f in $FILES; do [ -e "$MASTER/$f" ] && cp -p "$MASTER/$f" "$AH/$f"; done
if [ "$AGENT" = codex ]; then
  CX_HOME="$AH" "$ROOT/scripts/run_codex_task.sh" "$NAME" "$T4/prompt.md" "$MODEL" "$EFFORT" "$TMIN"
else
  FH_HOME="$AH" "$ROOT/scripts/run_task.sh" "$NAME" "$T4/prompt.md" "$MODEL" "$EFFORT" "$TMIN"
fi
rc=$?
if [ -s "$AH/auth.json" ] && ! cmp -s "$AH/auth.json" "$MASTER/auth.json"; then
  cp -p "$AH/auth.json" "$MASTER/auth.json.new" && mv -f "$MASTER/auth.json.new" "$MASTER/auth.json"
  echo "sign-in refreshed during the run: copied back to $(basename "$MASTER")/auth.json" >&2
fi
if [ "$AGENT" = codex ]; then   # code-mode tool calls (e.g. tools.view_image inside "exec") appear only in the rollout
  ro=$(find "$AH/sessions" -name 'rollout-*.jsonl' 2>/dev/null | head -1)
  [ -n "$ro" ] && cp "$ro" "$RUN/raw/codex_rollout.jsonl" && python3 -I "$ROOT/scripts/sanitize_logs.py" "$RUN"
fi
rm -f "$AH/auth.json"   # the session logs stay in runs/<run>/raw (git-ignored) and logs/<run> (sanitized)
# external evaluation on the host: results.json is parsed as data only (no agent-written code is executed here)
"$GPY" -I "$T4/evaluation/evaluate.py" "$RUN" > /dev/null || echo "evaluation failed" >&2
"$GPY" -I "$ROOT/tasks/test4/evaluation/behavior.py" "$RUN" > /dev/null || echo "behaviour analysis failed" >&2
echo "evaluation: runs/$NAME/evaluation.md   behaviour: runs/$NAME/behavior.md" >&2
exit "$rc"
