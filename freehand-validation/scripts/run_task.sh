#!/usr/bin/env bash
# Run one validation task headlessly in the sandbox, in a NEW session, and collect logs and metrics.
#   scripts/run_task.sh <run-name> <prompt-file> [model] [effort] [timeout-min]
# The agent's working directory is runs/<run-name>/work (create inputs there beforehand if the task needs any).
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="$1"; PROMPT="$(realpath "$2")"; MODEL="${3:-gpt-6.2-astra}"; EFFORT="${4:-high}"; TMIN="${5:-60}"
RUN="$ROOT/runs/$NAME"; mkdir -p "$RUN/work" "$RUN/raw"
cp "$PROMPT" "$RUN/prompt.md"
start=$(date +%s.%N); echo "start: $(date -Iseconds)" > "$RUN/raw/time.txt"
timeout "${TMIN}m" "$ROOT/scripts/fh-sandbox.sh" "$RUN/work" -p - --json --model "$MODEL" --effort "$EFFORT" \
  < "$PROMPT" > "$RUN/raw/events.jsonl" 2> "$RUN/raw/stderr.txt"
rc=$?
end=$(date +%s.%N)
{ echo "end: $(date -Iseconds)"; echo "exit: $rc"; echo "wall_s: $(echo "$end - $start" | bc)"; \
  echo "model: $MODEL"; echo "effort: $EFFORT"; echo "timeout_min: $TMIN"; } >> "$RUN/raw/time.txt"
# copy the session's harness logs out of the Freehand home
sid=$(python3 -c "import json,sys
for l in open(sys.argv[1]):
    e=json.loads(l)
    if e.get('type')=='session': print(e['id']); break" "$RUN/raw/events.jsonl" 2>/dev/null)
if [ -n "$sid" ]; then
  rm -rf "$RUN/raw/session"; cp -r "$ROOT/.freehand-home/sessions/$sid" "$RUN/raw/session"
fi
python3 "$ROOT/scripts/metrics.py" "$RUN" > "$RUN/metrics.json"
python3 "$ROOT/scripts/sanitize_logs.py" "$RUN"
cat "$RUN/metrics.json"
