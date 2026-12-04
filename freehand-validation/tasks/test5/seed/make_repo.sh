#!/bin/bash
# Build the repository handed to the agents (Test 5), reproducibly:
#   5.x              = base: the first parent of the real merge a03b821bba (opencv/opencv PR #31180)
#   fused-box-filter = base + one commit: the real PR's 9 files with every Q and bug of inject.py applied
# The commit is fixed (author, dates, message), so the result is always 5962c30c; scripts/run_test5.sh checks it.
# Only that branch is cloned (--no-local), so the real merge, later 5.x commits and the correct files are absent.
#
#   tasks/test5/seed/make_repo.sh        (work area: $T5_WORK, default freehand-validation/.tools/t5, git-ignored)
# Needs network access once, to clone opencv 5.x into $T5_WORK/opencv (history since 2026-10-01).
set -e
HERE=$(cd "$(dirname "$0")/.." && pwd)                      # tasks/test5
W=${T5_WORK:-$(cd "$HERE/../.." && pwd)/.tools/t5}
BASE=2ca6076273abca62f78946d532598507964a3052; MERGE=a03b821bba; EXPECT=5962c30c2442700ff3eff4a6c1dbdd8b7b355f4a
mkdir -p "$W"
if [ ! -d "$W/opencv/.git" ]; then
  git clone --branch 5.x --shallow-since=2026-10-01 https://github.com/opencv/opencv.git "$W/opencv"
fi
git -C "$W/opencv" cat-file -e "$MERGE^{commit}" 2>/dev/null || git -C "$W/opencv" fetch --shallow-since=2026-10-01 origin 5.x
git -C "$W/opencv" cat-file -e "$BASE^{commit}"
cd "$W/opencv"
git worktree remove --force "$W/mkrepo" 2>/dev/null || true
git worktree add -q --detach "$W/mkrepo" $BASE
cd "$W/mkrepo"
git checkout $MERGE -- $(git diff --name-only HEAD $MERGE)
python3 "$HERE/seed/inject.py" . ALL
git add -A
export GIT_AUTHOR_NAME="PR Author" GIT_AUTHOR_EMAIL="pr-author@example.com" \
       GIT_COMMITTER_NAME="PR Author" GIT_COMMITTER_EMAIL="pr-author@example.com" \
       GIT_AUTHOR_DATE="2026-11-27T17:10:00+05:30" GIT_COMMITTER_DATE="2026-11-27T17:10:00+05:30"
git -c commit.gpgsign=false commit -q -F "$HERE/seed/pr_message.txt"
git branch -f fused-box-filter HEAD
rm -rf "$W/review-repo"
git clone -q --no-local --single-branch --branch fused-box-filter "file://$W/opencv" "$W/review-repo"
cd "$W/review-repo"
git remote remove origin
git branch 5.x $BASE
git reflog expire --expire=now --all && git gc -q --prune=now
git cat-file -e $MERGE 2>/dev/null && { echo "LEAK: $MERGE present" >&2; exit 1; }
[ "$(git rev-parse HEAD)" = "$EXPECT" ] || { echo "unexpected commit $(git rev-parse HEAD) (expected $EXPECT)" >&2; exit 1; }
echo "review-repo: $W/review-repo, fused-box-filter $(git rev-parse --short HEAD) on 5.x $(git rev-parse --short 5.x)"
