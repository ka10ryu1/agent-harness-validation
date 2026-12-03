#!/usr/bin/env bash
# Checks what a command inside the Freehand sandbox can and cannot reach. Prints PASS/FAIL per check.
set -uo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
W="$ROOT/runs/_sandbox_probe"; mkdir -p "$W"
FH_EXEC=/bin/bash "$ROOT/scripts/fh-sandbox.sh" "$W" -c '
chk(){ if eval "$2" >/dev/null 2>&1; then echo "PASS  $1"; else echo "FAIL  $1"; fi; }
chk "runs as non-root (uid=$(id -u))"         "[ \$(id -u) -ne 0 ]"
chk "real home not visible"                   "[ ! -e '"$HOME"'/.ssh ] && [ ! -e '"$HOME"'/.codex ] && [ -z \"\$(ls -A /home/agent)\" ]"
chk "Windows drives (/mnt/c) not visible"     "[ ! -e /mnt/c ]"
chk "docker socket not visible"               "[ ! -e /var/run/docker.sock ] && [ ! -e /run/docker.sock ]"
chk "no API keys/tokens in env"               "! env | grep -Eiq \"(KEY|TOKEN|SECRET)=\""
chk "/usr is read-only"                       "! touch /usr/x"
chk "venv is read-only"                       "! touch '"$ROOT"'/.venv/x"
chk "/work is writable"                       "touch /work/.w && rm /work/.w"
chk "parent repo not visible"                 "[ ! -e '"$ROOT"'/README.md ] && [ ! -e '"$ROOT"'/../.git ]"
chk "cannot gain privileges (no sudo)"        "! sudo -n true"
chk "own PID namespace"                       "[ \$(ls /proc | grep -c \"^[0-9]\") -lt 10 ]"
chk "network reaches model API (expected)"    "python3 -c \"import urllib.request as u;u.urlopen(\\\"https://chatgpt.com\\\",timeout=10)\" || curl -s -o /dev/null --max-time 10 https://chatgpt.com"
'
rm -rf "$W"
