#!/usr/bin/env bash
# Run tasks/<test>/external_check.sh inside the sandbox against runs/<run>/work (agent-written code never runs on the host).
#   scripts/external_check.sh <test> <run-name>
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
W="$ROOT/runs/$2/work"
cp "$ROOT/tasks/$1/external_check.sh" "$W/.external_check.sh"
FH_EXEC=/bin/bash "$ROOT/scripts/fh-sandbox.sh" "$W" /work/.external_check.sh 2>&1 | tee "$ROOT/runs/$2/external_check.txt"
rm -f "$W/.external_check.sh"
