#!/bin/bash
# Build the repository handed to the agents (Test 5b), reproducibly:
#   5.x  = base: one commit without history. Its tree is opencv 5.x at 2ca6076 (the parent of PR #31180)
#          with PRs #30867, #30092 and #30570 reverted (they were merged earlier). Conflicts of those reverts
#          (test files only) keep the pre-PR side (resolve_theirs.py). The tree must hash to BASE_TREE.
#   five branches = base + one commit each: the real PR diff, trimmed tests and the seeded bugs (inject.py).
# Commits are fixed (author, dates, messages), so the branch heads always hash the same; run_test5b.sh checks them.
#
#   tasks/test5b/seed/make_repo.sh                 build $T5_WORK/review-repo-5b
#   tasks/test5b/seed/make_repo.sh --verify-tree   instead stage the five clean PR diffs on $T5_WORK/t5b-try
#                                                  (a worktree of the opencv clone, created if missing; the tree
#                                                  that seed/build.sh and seed/verify.sh build)
# Work area: $T5_WORK (default freehand-validation/.tools/t5, git-ignored). Needs the opencv clone that
# tasks/test5/seed/make_repo.sh makes (plus PR #31230, merged later: fetched here if missing).
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)                      # tasks/test5b
W=${T5_WORK:-$(cd "$HERE/../.." && pwd)/.tools/t5}
BASE=2ca6076273abca62f78946d532598507964a3052
BASE_TREE=38c4cd78b45f8441c949dd8409f18c2ecad4fdf3
REVERTS="7fd928ae dd7163bd d73763f0"                         # #30867 #30092 #30570, in this order
# branch:PR diff (parent..merge):date of the commit
PRS="cornersubpix-parallel:7fd928ae^1..7fd928ae:2026-11-02T10:12:00+05:30
calchist-parallel:dd7163bd^1..dd7163bd:2026-11-06T15:40:00+05:30
reduce-8s-32s:d73763f0^1..d73763f0:2026-11-12T09:05:00+05:30
setto-memset:35b5ce15^1..35b5ce15:2026-11-19T18:22:00+05:30
fused-box-filter:$BASE..a03b821bba:2026-11-27T17:10:00+05:30"
declare -A BUGSET=([cornersubpix-parallel]=cornersubpix [calchist-parallel]=calchist [reduce-8s-32s]=reduce
                   [setto-memset]=setto [fused-box-filter]=boxfilter)
EXPECT_FILE=$HERE/seed/expected_heads.txt                    # branch hash per line, written by the first run

O=$W/opencv
for c in $BASE a03b821bba 35b5ce15 $REVERTS; do
  git -C "$O" cat-file -e "$c^{commit}" 2>/dev/null || git -C "$O" fetch --shallow-since=2026-10-01 origin 5.x
done

fixed_env() {
  export GIT_AUTHOR_NAME="$1" GIT_AUTHOR_EMAIL="$2" GIT_COMMITTER_NAME="$1" GIT_COMMITTER_EMAIL="$2" \
         GIT_AUTHOR_DATE="$3" GIT_COMMITTER_DATE="$3"
}

# ---- base tree: revert the three PRs on top of BASE (in a scratch worktree)
S=$W/mkrepo5b
git -C "$O" worktree remove --force "$S" 2>/dev/null || true
git -C "$O" worktree add -q --detach "$S" $BASE
cd "$S"
fixed_env "build" "build@example.com" "2026-11-01T00:00:00+00:00"
for c in $REVERTS; do
  if ! git -c commit.gpgsign=false revert -m 1 --no-edit $c >/dev/null 2>&1; then
    files=$(git diff --name-only --diff-filter=U)
    python3 "$HERE/seed/resolve_theirs.py" $files
    git add $files
    git -c commit.gpgsign=false -c core.editor=true revert --continue >/dev/null
  fi
done
tree=$(git rev-parse HEAD^{tree})
[ "$tree" = "$BASE_TREE" ] || { echo "base tree $tree (expected $BASE_TREE)" >&2; exit 1; }

if [ "${1:-}" = "--verify-tree" ]; then
  T=$W/t5b-try
  if [ -e "$T/.git" ]; then
    git -C "$T" checkout -q --detach "$(git rev-parse HEAD)"
  else
    git -C "$O" worktree add -q --detach "$T" "$(git rev-parse HEAD)"
  fi
  git -C "$T" reset -q --hard
  while IFS=: read -r br range date; do
    git -C "$O" diff "${range%%..*}" "${range##*..}" | git -C "$T" apply --index
  done <<< "$PRS"
  echo "t5b-try: base + five PR diffs staged (reset point for seed/verify.sh)"
  git -C "$O" worktree remove --force "$S"
  exit 0
fi

# ---- the repository given to the agents, built directly from the scratch tree: only six commits
R=$W/review-repo-5b
rm -rf "$R"
git init -q -b 5.x "$R"
RG() { GIT_DIR="$R/.git" GIT_WORK_TREE="$S" git -c commit.gpgsign=false "$@"; }
# index from the scratch tree's own file list (git add -A would drop tracked files that .gitignore matches)
RGLOAD() { RG read-tree --empty; git ls-files -z | RG update-index --add -z --stdin; }
RGLOAD
[ "$(RG write-tree)" = "$BASE_TREE" ] || { echo "base tree differs in the review repo" >&2; exit 1; }
fixed_env "OpenCV" "opencv@example.com" "2026-11-01T09:00:00+00:00"
base=$(echo "5.x snapshot" | RG commit-tree "$BASE_TREE")
RG update-ref refs/heads/5.x $base

heads=""
while IFS=: read -r br range date; do
  git reset -q --hard && git clean -fdq
  git -C "$O" diff "${range%%..*}" "${range##*..}" | git apply --index
  python3 "$HERE/seed/inject.py" . T ${BUGSET[$br]} >/dev/null
  git add -u
  RGLOAD
  fixed_env "PR Author" "pr-author@example.com" "$date"
  c=$(RG commit-tree "$(RG write-tree)" -p $base -F "$HERE/seed/pr_messages/$br.txt")
  RG update-ref refs/heads/$br $c
  heads+="$br $c"$'\n'
done <<< "$PRS"
git reset -q --hard && git clean -fdq
cd "$R"
git reset -q --hard 5.x
git reflog expire --expire=now --all && git gc -q --prune=now
n=$(git rev-list --all | wc -l)
[ "$n" = 6 ] || { echo "LEAK: $n commits (expected 6)" >&2; exit 1; }
for c in $BASE a03b821bba 35b5ce15 $REVERTS; do
  git cat-file -e "$c" 2>/dev/null && { echo "LEAK: $c present" >&2; exit 1; }
done
git -C "$O" worktree remove --force "$S"

printf '%s' "$heads" > "$W/review-repo-5b.heads"
if [ -f "$EXPECT_FILE" ]; then
  diff -u "$EXPECT_FILE" "$W/review-repo-5b.heads" || { echo "unexpected branch heads" >&2; exit 1; }
else
  cp "$W/review-repo-5b.heads" "$EXPECT_FILE"; echo "wrote $EXPECT_FILE"
fi
echo "review-repo-5b: $R"; git branch -v
