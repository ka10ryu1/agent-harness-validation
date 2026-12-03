#!/usr/bin/env bash
# Sign in with ChatGPT (Plus/Pro) into the sandbox's own Freehand home (./.freehand-home), not ~/.freehand.
# Open the printed URL in your Windows browser; the callback returns to 127.0.0.1:1455 in WSL (localhost forwarding).
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
mkdir -p "$ROOT/runs/_login"
exec "$ROOT/scripts/fh-sandbox.sh" "$ROOT/runs/_login" login --no-browser "$@"
