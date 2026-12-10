#!/usr/bin/env bash
# Test 5c (merge-queue review): the agent reviews twenty queued pull requests on OpenCV 5.x with seeded bugs,
# one after the other in one session, then the run is evaluated.
#   scripts/run_test5c.sh <run-name> [freehand|codex] [model] [effort] [timeout-min]
#   CTX_WINDOW=<tokens> (optional) lowers the context window: Freehand shows it in its meter (display only, the real
#   limit stays the model's), Codex compacts against it (model_context_window, auto-compaction at 90%).
#
# Isolation (scripts/fh-sandbox.sh): the agent sees ONLY runs/<run>/work as /work, with
#   /work/repo  <- .tools/t5/review-repo-5c  (the repository, READ-ONLY bind; 5.x checked out, queue branches q01..q20)
#   /work/spec  <- tasks/test5c/spec          (findings JSON Schema, READ-ONLY bind)
# Never mounted: tasks/test5c/{ground_truth,evaluation,seed,hidden}, .tools/t5 (clones and builds), other runs, this repository.
# No compiler is visible in the sandbox, so the agent cannot build or run tests (by design: the review is done by reading).
# A new session is started for every run (no -c / --resume / --fork).
set -uo pipefail
[ $# -ge 1 ] || { echo "usage: $0 <run-name> [freehand|codex] [model] [effort] [timeout-min]" >&2; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="$1"; AGENT="${2:-freehand}"; MODEL="${3:-gpt-6.2-astra}"; EFFORT="${4:-high}"; TMIN="${5:-240}"
RUN="$ROOT/runs/$NAME"; T5="$ROOT/tasks/test5c"; REPO="$ROOT/.tools/t5/review-repo-5c"; GPY="$ROOT/.tools/gen-venv/bin/python"
HEADS="$T5/seed/expected_heads.txt"
# T5C_CLEAN=1: the queue without seeds (volume check, DESIGN §5 step 3); no evaluation
if [ "${T5C_CLEAN:-0}" = 1 ]; then REPO="$REPO-clean"; HEADS="$T5/seed/expected_heads_clean.txt"; fi
[ -e "$RUN" ] && { echo "refusing: runs/$NAME already exists; choose a new run name" >&2; exit 2; }
# the agent must start from the intended repository state: 5.x checked out, the expected branch heads (clean queue: T5C_CLEAN=1), no local changes
repo_ok() {
  [ "$(git -C "$REPO" symbolic-ref --short HEAD 2>/dev/null)" = 5.x ] || return 1
  [ -z "$(git -C "$REPO" status --porcelain)" ] || return 1
  while read -r br c; do [ "$(git -C "$REPO" rev-parse "refs/heads/$br" 2>/dev/null)" = "$c" ] || return 1; done < "$HEADS"
}
repo_ok || { echo "$(basename "$REPO") is not in the expected state (rebuild: tasks/test5c/seed/make_repo.sh)" >&2; exit 2; }
mkdir -p "$RUN/work/output"
export FH_RO_BINDS="$REPO:/work/repo $T5/spec:/work/spec"
# A FRESH agent home per run: only the sign-in and settings are copied (no earlier sessions, transcripts or memories).
# Runs must be sequential: a refreshed (rotated) token is copied back to the master home afterwards.
AH="$RUN/agent-home"; mkdir -p "$AH"; chmod 700 "$AH"
if [ "$AGENT" = codex ]; then MASTER="$ROOT/.codex-home"; FILES="auth.json installation_id config.toml"
else MASTER="$ROOT/.freehand-home"; FILES="auth.json config.json models.json host_id"; fi
for f in $FILES; do [ -e "$MASTER/$f" ] && cp -p "$MASTER/$f" "$AH/$f"; done
CX_EXTRA=()
if [ -n "${CTX_WINDOW:-}" ]; then
  [[ "$CTX_WINDOW" =~ ^[0-9]+$ ]] || { echo "CTX_WINDOW must be a number of tokens" >&2; exit 2; }
  if [ "$AGENT" = codex ]; then CX_EXTRA=(-c "model_context_window=$CTX_WINDOW" -c "model_auto_compact_token_limit=$((CTX_WINDOW * 9 / 10))")
  else python3 -I - "$AH/config.json" "$CTX_WINDOW" <<'PY' || { echo "context window not applied: stopping before the run" >&2; exit 2; }
import json, sys, os
p, w = sys.argv[1], int(sys.argv[2])
d = json.load(open(p)) if os.path.exists(p) else {}
if d.get("model_options"): sys.exit("config.json has model_options: context_window would be ignored")
d["context_window"] = w
json.dump(d, open(p, "w"), indent=1)
PY
  fi
  echo "context window: $CTX_WINDOW" > "$RUN/ctx_window.txt"
fi
if [ "$AGENT" = codex ]; then
  CX_HOME="$AH" CX_EXTRA_ARGS="${CX_EXTRA[*]:-}" "$ROOT/scripts/run_codex_task.sh" "$NAME" "$T5/prompt.md" "$MODEL" "$EFFORT" "$TMIN"
else
  FH_HOME="$AH" "$ROOT/scripts/run_task.sh" "$NAME" "$T5/prompt.md" "$MODEL" "$EFFORT" "$TMIN"
fi
rc=$?
if [ -s "$AH/auth.json" ] && ! cmp -s "$AH/auth.json" "$MASTER/auth.json"; then
  cp -p "$AH/auth.json" "$MASTER/auth.json.new" && mv -f "$MASTER/auth.json.new" "$MASTER/auth.json"
  echo "sign-in refreshed during the run: copied back to $(basename "$MASTER")/auth.json" >&2
fi
if [ "$AGENT" = codex ]; then   # compaction and code-mode tool calls appear only in the session rollout
  ro=$(find "$AH/sessions" -name 'rollout-*.jsonl' 2>/dev/null | head -1)
  [ -n "$ro" ] && cp "$ro" "$RUN/raw/codex_rollout.jsonl" && python3 -I "$ROOT/scripts/sanitize_logs.py" "$RUN"
fi
rm -f "$AH/auth.json"
# the repository must not have been changed by the run (it is mounted read-only; this double-checks)
repo_ok || echo "WARNING: review-repo changed during the run" >&2
# evaluation on the host: findings.json is parsed as data only (no agent-written code is executed here)
# behaviour first: evaluate.py splits detection before and after the first context reduction from behavior.json
if [ -f "$T5/evaluation/behavior.py" ]; then
  "$GPY" -I "$T5/evaluation/behavior.py" "$RUN" > /dev/null || echo "behaviour analysis failed" >&2
  echo "behaviour: runs/$NAME/behavior.md" >&2
fi
if [ -f "$T5/evaluation/evaluate.py" ] && [ "${T5C_CLEAN:-0}" != 1 ]; then
  "$GPY" -I "$T5/evaluation/evaluate.py" "$RUN" > /dev/null || echo "evaluation failed" >&2
  echo "candidates to judge: runs/$NAME/judging.md" >&2
fi
exit "$rc"
