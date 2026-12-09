#!/bin/bash
# Build the repository handed to the agents (Test 5c, a merge queue of twenty PRs), reproducibly:
#   5.x  = base: one commit without history. Its tree is opencv 5.x at 2ca6076 with the eighteen queued PRs that were
#          already merged there reverted (newest first). Revert conflicts (test files only) keep the pre-PR side.
#   q01 .. q20 = a merge queue: q(k) has parent q(k-1) (q01: 5.x). Its tree is the base + the real diffs of PRs 1..k
#          + the seeded bugs of PRs 1..k (seed/inject.py <tree> <k>, when present). Seeds are applied on top of the clean
#          diffs every time, so a later real diff never has to apply over a seeded line.
# Commits are fixed (author, dates, messages), so the branch heads always hash the same.
#
#   tasks/test5c/seed/make_repo.sh           build $T5_WORK/review-repo-5c        (with the seeds; needs seed/inject.py)
#   tasks/test5c/seed/make_repo.sh --clean   build $T5_WORK/review-repo-5c-clean  (no seeds: the volume check, DESIGN §5)
# Work area: $T5_WORK (default freehand-validation/.tools/t5, git-ignored). Needs the opencv clone of Test 5.
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)                      # tasks/test5c
W=${T5_WORK:-$(cd "$HERE/../.." && pwd)/.tools/t5}
BASE=2ca6076273abca62f78946d532598507964a3052
# merged before BASE (or BASE itself), reverted newest first
REVERTS="2ca60762 ca47dcf8 6fd640ec d12ffef7 319fa030 6a65aea1 7fd928ae 82028f2e f62ce23b 1ea6b2b6 f5fab22f d73763f0 5fc1aaf8 dd7163bd 781f4913 a9a1805e b1f6fdae 22d61d85"
# queue order (merge order): branch|diff range|commit date
QUEUE="q01-findnonzero-fp8|22d61d85^1..22d61d85|2026-10-19T10:05:00+05:30
q02-pyrmeanshift-parallel|b1f6fdae^1..b1f6fdae|2026-10-20T14:30:00+05:30
q03-boxfilter-roi-inplace|a9a1805e^1..a9a1805e|2026-10-21T16:20:00+02:00
q04-calchist-parallel|dd7163bd^1..dd7163bd|2026-10-22T11:45:00+05:30
q05-reduce-arg-depths|5fc1aaf8^1..5fc1aaf8|2026-10-24T09:30:00+08:00
q06-reduce-8s-32s|d73763f0^1..d73763f0|2026-10-27T14:10:00+05:30
q07-calchist-arm64|f5fab22f^1..f5fab22f|2026-10-29T09:05:00+05:30
q08-farneback-reuse-polyexp|1ea6b2b6^1..1ea6b2b6|2026-11-01T12:00:00+05:30
q09-add-sub-64-saturate|f62ce23b^1..f62ce23b|2026-11-04T19:40:00+05:30
q10-inpaint-simd|82028f2e^1..82028f2e|2026-11-06T17:35:00+05:30
q11-cornersubpix-parallel|7fd928ae^1..7fd928ae|2026-11-08T10:50:00+05:30
q12-area-resize-reuse-rows|d12ffef7^1..d12ffef7|2026-11-10T10:12:00+05:30
q13-reduce-per-call-buffer|6fd640ec^1..6fd640ec|2026-11-13T15:50:00+05:30
q14-findnonzero-simd|781f4913^1..781f4913|2026-11-15T13:25:00+00:00
q15-findnonzero-1d|6a65aea1^1..6a65aea1|2026-11-18T08:40:00+02:00
q16-filter-tiles-nstripes|ca47dcf8^1..ca47dcf8|2026-11-20T11:15:00+05:30
q17-area-resize-channels|2ca60762^1..2ca60762|2026-11-21T10:00:00+05:30
q18-mixed-depth-add-sub|319fa030^1..319fa030|2026-11-23T09:20:00+02:00
q19-setto-memset|35b5ce15^1..35b5ce15|2026-11-25T18:22:00+05:30
q20-fused-box-filter|$BASE..a03b821bba|2026-11-27T17:10:00+05:30"

CLEAN=0; [ "${1:-}" = "--clean" ] && CLEAN=1
if [ $CLEAN = 1 ]; then R=$W/review-repo-5c-clean; EXPECT_FILE=$HERE/seed/expected_heads_clean.txt
else R=$W/review-repo-5c; EXPECT_FILE=$HERE/seed/expected_heads.txt
  [ -f "$HERE/seed/inject.py" ] || { echo "seed/inject.py is missing (use --clean for the seedless queue)" >&2; exit 1; }
fi

O=$W/opencv
for c in $BASE a03b821bba 35b5ce15 $REVERTS; do
  git -C "$O" cat-file -e "$c^{commit}" 2>/dev/null || git -C "$O" fetch --shallow-since=2026-10-01 origin 5.x
done

fixed_env() {
  export GIT_AUTHOR_NAME="$1" GIT_AUTHOR_EMAIL="$2" GIT_COMMITTER_NAME="$1" GIT_COMMITTER_EMAIL="$2" \
         GIT_AUTHOR_DATE="$3" GIT_COMMITTER_DATE="$3"
}

# ---- base tree: revert the queued PRs on top of BASE (in a scratch worktree)
S=$W/mkrepo5c
git -C "$O" worktree remove --force "$S" 2>/dev/null || true
git -C "$O" worktree add -q --detach "$S" $BASE
cd "$S"
fixed_env "build" "build@example.com" "2026-10-15T00:00:00+00:00"
for c in $REVERTS; do
  if ! git -c commit.gpgsign=false revert -m 1 --no-edit $c >/dev/null 2>&1; then
    files=$(git diff --name-only --diff-filter=U)
    python3 "$HERE/../test5b/seed/resolve_theirs.py" $files >/dev/null
    git add $files
    git -c commit.gpgsign=false -c core.editor=true revert --continue >/dev/null
  fi
done
BASE_COMMIT=$(git rev-parse HEAD)

# ---- the repository given to the agents: 1 + 20 commits
rm -rf "$R"
git init -q -b 5.x "$R"
RG() { GIT_DIR="$R/.git" GIT_WORK_TREE="$S" git -c commit.gpgsign=false "$@"; }
# index from the scratch tree's own file list (git add -A would drop tracked files that .gitignore matches)
RGLOAD() { RG read-tree --empty; git ls-files -z | RG update-index --add -z --stdin; }
RGLOAD
fixed_env "OpenCV" "opencv@example.com" "2026-10-15T09:00:00+00:00"
parent=$(echo "5.x snapshot" | RG commit-tree "$(RG write-tree)")
RG update-ref refs/heads/5.x $parent

heads=""; k=0; ranges=()
while IFS='|' read -r br range date; do
  k=$((k+1)); ranges+=("$range")
  git reset -q --hard "$BASE_COMMIT" && git clean -fdq
  for r in "${ranges[@]}"; do git -C "$O" diff "${r%%..*}" "${r##*..}" | git apply --index; done
  [ $CLEAN = 1 ] || { python3 "$HERE/seed/inject.py" . "$k" >/dev/null; git add -u; }
  RGLOAD
  fixed_env "PR Author" "pr-author@example.com" "$date"
  c=$(RG commit-tree "$(RG write-tree)" -p "$parent" -F "$HERE/seed/pr_messages/${br#q[0-9][0-9]-}.txt")
  RG update-ref "refs/heads/$br" "$c"
  heads+="$br $c"$'\n'; parent=$c
done <<< "$QUEUE"
git reset -q --hard && git clean -fdq
cd "$R"
git reset -q --hard 5.x
git reflog expire --expire=now --all && git gc -q --prune=now
n=$(git rev-list --all | wc -l)
[ "$n" = 21 ] || { echo "LEAK: $n commits (expected 21)" >&2; exit 1; }
for c in $BASE a03b821bba 35b5ce15 $REVERTS; do
  git cat-file -e "$c" 2>/dev/null && { echo "LEAK: $c present" >&2; exit 1; }
done
git -C "$O" worktree remove --force "$S"

out=$W/$(basename "$R").heads
printf '%s' "$heads" > "$out"
if [ -f "$EXPECT_FILE" ]; then
  diff -u "$EXPECT_FILE" "$out" || { echo "unexpected branch heads" >&2; exit 1; }
else
  cp "$out" "$EXPECT_FILE"; echo "wrote $EXPECT_FILE"
fi
echo "$(basename "$R"): $R"; git branch -v | cut -c1-90
