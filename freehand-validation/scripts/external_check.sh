#!/usr/bin/env bash
# Run tasks/<test>/external_check.sh inside the sandbox against runs/<run>/work (agent-written code never runs on the host).
#   scripts/external_check.sh <test> <run-name>      exits with the checker's status (0 = all checks passed)
set -uo pipefail
[ $# -eq 2 ] || { echo "usage: $0 <test> <run-name>" >&2; exit 2; }
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
W="$ROOT/runs/$2/work"
[ -d "$W" ] || { echo "no such run: $W" >&2; exit 2; }
cp "$ROOT/tasks/$1/external_check.sh" "$W/.external_check.sh" || exit 2
FH_EXEC=/bin/bash "$ROOT/scripts/fh-sandbox.sh" "$W" /work/.external_check.sh 2>&1 | tee "$ROOT/runs/$2/external_check.txt"
rc=${PIPESTATUS[0]}
rm -f "$W/.external_check.sh"
exit "$rc"
