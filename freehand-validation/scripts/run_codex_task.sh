#!/usr/bin/env bash
# Run one task with Codex CLI under the SAME bubblewrap sandbox as Freehand (Codex's own sandbox is bypassed because
# the external sandbox already provides the boundary; nested user namespaces are not available inside bwrap).
#   scripts/run_codex_task.sh <run-name> <prompt-file> [model] [effort] [timeout-min]
#   CX_EXTRA_ARGS (optional): extra Codex options, e.g. "-c model_context_window=96000" (no spaces inside a value)
set -uo pipefail
[ $# -ge 2 ] || { echo "usage: $0 <run-name> <prompt-file> [model] [effort] [timeout-min]" >&2; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="$1"; PROMPT="$(realpath "$2")"; MODEL="${3:-gpt-6.2-astra}"; EFFORT="${4:-high}"; TMIN="${5:-60}"
RUN="$ROOT/runs/$NAME"
# Never reuse a run directory: a completed run's work/ holds the previous agent's solution, so a new session would not
# start from the intended initial state, and its metrics/logs would be overwritten. Stage inputs (e.g. Test 3 data)
# in runs/<new-name>/work beforehand; anything already in work/ is given to the agent as its starting state.
if [ -e "$RUN/metrics.json" ] || [ -e "$RUN/raw/events.jsonl" ]; then
  echo "refusing: runs/$NAME already contains a completed run; choose a new run name" >&2; exit 2
fi
mkdir -p "$RUN/work" "$RUN/raw"
cp "$PROMPT" "$RUN/prompt.md"
start=$(date +%s.%N); echo "start: $(date -Iseconds)" > "$RUN/raw/time.txt"
AGENT=codex timeout "${TMIN}m" "$ROOT/scripts/fh-sandbox.sh" "$RUN/work" exec --json \
  -m "$MODEL" -c model_reasoning_effort="\"$EFFORT\"" ${CX_EXTRA_ARGS:-} \
  --dangerously-bypass-approvals-and-sandbox --skip-git-repo-check --ignore-user-config --ignore-rules \
  -o /work/.codex_last_message.md - < "$PROMPT" > "$RUN/raw/events.jsonl" 2> "$RUN/raw/stderr.txt"
rc=$?
end=$(date +%s.%N)
mv -f "$RUN/work/.codex_last_message.md" "$RUN/raw/last_message.md" 2>/dev/null
{ echo "end: $(date -Iseconds)"; echo "exit: $rc"; echo "wall_s: $(echo "$end - $start" | bc)"; \
  echo "model: $MODEL"; echo "effort: $EFFORT"; echo "timeout_min: $TMIN"; echo "agent: codex $("$ROOT/.tools/codex/codex" --version)"; } >> "$RUN/raw/time.txt"
python3 "$ROOT/scripts/metrics_codex.py" "$RUN" > "$RUN/metrics.json"
python3 "$ROOT/scripts/sanitize_logs.py" "$RUN"
cat "$RUN/metrics.json"
# Logs and metrics are collected either way; report the agent run's own status (timeout: 124) to the caller.
exit "$rc"
