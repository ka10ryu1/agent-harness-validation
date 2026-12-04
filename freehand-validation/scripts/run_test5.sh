#!/usr/bin/env bash
# Test 5 (code review): the agent reviews a pull request on OpenCV 5.x with seeded bugs, then the run is evaluated.
#   scripts/run_test5.sh <run-name> [freehand|codex] [model] [effort] [timeout-min]
#
# Isolation (scripts/fh-sandbox.sh): the agent sees ONLY runs/<run>/work as /work, with
#   /work/repo  <- .tools/t5/review-repo  (the repository, READ-ONLY bind; branch fused-box-filter checked out)
#   /work/spec  <- tasks/test5/spec       (findings JSON Schema, READ-ONLY bind)
# Never mounted: tasks/test5/{ground_truth,evaluation,seed,hidden}, .tools/t5 (clones and builds), other runs, this repository.
# No compiler is visible in the sandbox, so the agent cannot build or run tests (by design: the review is done by reading).
# A new session is started for every run (no -c / --resume / --fork).
set -uo pipefail
[ $# -ge 1 ] || { echo "usage: $0 <run-name> [freehand|codex] [model] [effort] [timeout-min]" >&2; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
NAME="$1"; AGENT="${2:-freehand}"; MODEL="${3:-gpt-6.2-astra}"; EFFORT="${4:-high}"; TMIN="${5:-120}"
RUN="$ROOT/runs/$NAME"; T5="$ROOT/tasks/test5"; REPO="$ROOT/.tools/t5/review-repo"; GPY="$ROOT/.tools/gen-venv/bin/python"
PR_COMMIT=5962c30c2442700ff3eff4a6c1dbdd8b7b355f4a
[ -e "$RUN" ] && { echo "refusing: runs/$NAME already exists; choose a new run name" >&2; exit 2; }
# the agent must start from the intended repository state: the PR commit checked out, no local changes
[ "$(git -C "$REPO" rev-parse HEAD 2>/dev/null)" = "$PR_COMMIT" ] || { echo "review-repo is not at $PR_COMMIT (rebuild: tasks/test5/seed/make_repo.sh)" >&2; exit 2; }
[ -z "$(git -C "$REPO" status --porcelain)" ] || { echo "review-repo has local changes (rebuild: tasks/test5/seed/make_repo.sh)" >&2; exit 2; }
mkdir -p "$RUN/work/output"
export FH_RO_BINDS="$REPO:/work/repo $T5/spec:/work/spec"
# A FRESH agent home per run: only the sign-in and settings are copied (no earlier sessions, transcripts or memories).
# Runs must be sequential: a refreshed (rotated) token is copied back to the master home afterwards.
AH="$RUN/agent-home"; mkdir -p "$AH"; chmod 700 "$AH"
if [ "$AGENT" = codex ]; then MASTER="$ROOT/.codex-home"; FILES="auth.json installation_id config.toml"
else MASTER="$ROOT/.freehand-home"; FILES="auth.json config.json models.json host_id"; fi
for f in $FILES; do [ -e "$MASTER/$f" ] && cp -p "$MASTER/$f" "$AH/$f"; done
if [ "$AGENT" = codex ]; then
  CX_HOME="$AH" "$ROOT/scripts/run_codex_task.sh" "$NAME" "$T5/prompt.md" "$MODEL" "$EFFORT" "$TMIN"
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
[ "$(git -C "$REPO" rev-parse HEAD)" = "$PR_COMMIT" ] && [ -z "$(git -C "$REPO" status --porcelain)" ] \
  || echo "WARNING: review-repo changed during the run" >&2
# evaluation on the host: findings.json is parsed as data only (no agent-written code is executed here)
"$GPY" -I "$T5/evaluation/evaluate.py" "$RUN" > /dev/null || echo "evaluation failed" >&2
"$GPY" -I "$T5/evaluation/behavior.py" "$RUN" > /dev/null || echo "behaviour analysis failed" >&2
echo "candidates to judge: runs/$NAME/judging.md   behaviour: runs/$NAME/behavior.md" >&2
exit "$rc"
