#!/usr/bin/env bash
# Run Freehand inside a rootless bubblewrap sandbox.
#
#   scripts/fh-sandbox.sh <workdir> [freehand args...]
#   AGENT=codex scripts/fh-sandbox.sh <workdir> [codex args...]   (same sandbox, Codex with its own ./.codex-home)
#
# What the model's commands can see:
#   /work            the <workdir> you pass (read-write)            <- the only project files it can touch
#   /freehand-home   $FH_HOME (default: ./.freehand-home), read-write  (sign-in, sessions, settings)
#   /usr, a few /etc files, this directory's .venv/.tools          (read-only)
#   /tmp, $HOME=/home/agent                                         (empty tmpfs, discarded on exit)
# What it cannot see: your real home (~/.ssh, ~/.gitconfig, ~/.config/gcloud, ~/.codex, ...), /mnt/c (Windows
# drives), the Docker socket, any other repository. The environment is cleared (no API keys or tokens inherited).
# It runs as your user (non-root), in its own user/PID/IPC/UTS namespaces, and gains no privileges.
# NOT isolated: the network (Freehand has to reach the model API), so anything inside /work can be sent out.
#
# Optional (Test 4):
#   FH_OCR=1        also mount .tools/ocr (Poppler, Tesseract+jpn, fonts) and .tools/ocr-venv (PyMuPDF, Pillow, OpenCV,
#                   pytesseract, jsonschema) read-only, and put them first on PATH (`python3` is then the ocr-venv one)
#   FH_RO_BINDS="<host-dir>:<sandbox-path> ..."   extra READ-ONLY binds, e.g. "runs/x/input:/work/input"; the sandbox
#                   path must be under /work. Used to give the agent read-only inputs/specs inside its work directory
#                   (the agent cannot modify them; nothing else from the host, e.g. ground truth, is mounted).
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
[ $# -ge 1 ] || { echo "usage: $0 <workdir> [freehand args...]" >&2; exit 2; }
WORKDIR="$(realpath -m "$1")"; shift
mkdir -p "$WORKDIR"
AGENT="${AGENT:-freehand}"
# Each agent sees only its own credential home, never the other's.
if [ "$AGENT" = codex ]; then
  AG_HOME="$(realpath -m "${CX_HOME:-$ROOT/.codex-home}")"; AG_MNT=/codex-home; AG_VAR=CODEX_HOME
  AG_BIN="$ROOT/.tools/codex/codex"
else
  AG_HOME="$(realpath -m "${FH_HOME:-$ROOT/.freehand-home}")"; AG_MNT=/freehand-home; AG_VAR=FREEHAND_HOME
  AG_BIN="$ROOT/.venv/bin/freehand"
fi
mkdir -p "$AG_HOME"; chmod 700 "$AG_HOME"

case "$WORKDIR" in
  "$HOME"|"$HOME/"|/|"$ROOT") echo "refusing to mount $WORKDIR as the work directory" >&2; exit 2;;
esac

args=(
  --unshare-user --unshare-pid --unshare-ipc --unshare-uts --unshare-cgroup-try
  --die-with-parent
  --ro-bind /usr /usr
  --symlink usr/bin /bin --symlink usr/lib /lib --symlink usr/lib64 /lib64 --symlink usr/sbin /sbin
  --ro-bind /etc/ssl /etc/ssl --ro-bind-try /etc/ca-certificates /etc/ca-certificates
  --ro-bind /etc/passwd /etc/passwd --ro-bind /etc/group /etc/group
  --ro-bind /etc/hosts /etc/hosts --ro-bind-try /etc/nsswitch.conf /etc/nsswitch.conf
  --ro-bind "$(readlink -f /etc/resolv.conf)" /etc/resolv.conf
  --ro-bind-try /etc/localtime /etc/localtime --ro-bind-try /etc/alternatives /etc/alternatives
  --proc /proc --dev /dev --tmpfs /tmp
  --tmpfs /home --dir /home/agent
  --ro-bind "$ROOT/.tools/python" "$ROOT/.tools/python"
  --ro-bind "$ROOT/.venv" "$ROOT/.venv"
  --ro-bind-try "$ROOT/.tools/codex" "$ROOT/.tools/codex"
  --bind "$AG_HOME" "$AG_MNT"
  --bind "$WORKDIR" /work
  --chdir /work
  --clearenv
  --setenv HOME /home/agent
  --setenv USER agent
  --setenv "$AG_VAR" "$AG_MNT"
  --setenv LANG C.UTF-8
  --setenv TERM "${TERM:-xterm-256color}"
  --setenv PYTHONDONTWRITEBYTECODE 1
  --setenv PYTHONUNBUFFERED 1
)
SBX_PATH="$ROOT/.venv/bin:$ROOT/.tools/codex/codex-path:/usr/local/bin:/usr/bin:/bin"
if [ "${FH_OCR:-0}" = 1 ]; then
  [ -d "$ROOT/.tools/ocr/bin" ] && [ -x "$ROOT/.tools/ocr-venv/bin/python" ] || { echo "FH_OCR=1 needs scripts/setup_ocr.sh" >&2; exit 2; }
  args+=(--ro-bind "$ROOT/.tools/ocr" "$ROOT/.tools/ocr" --ro-bind "$ROOT/.tools/ocr-venv" "$ROOT/.tools/ocr-venv")
  SBX_PATH="$ROOT/.tools/ocr/bin:$ROOT/.tools/ocr-venv/bin:$SBX_PATH"
fi
args+=(--setenv PATH "$SBX_PATH")
for b in ${FH_RO_BINDS:-}; do
  src="$(realpath -e "${b%%:*}")"; dst="${b#*:}"
  case "$dst" in /work/*) ;; *) echo "FH_RO_BINDS target must be under /work: $dst" >&2; exit 2;; esac
  case "$dst" in *..*) echo "bad FH_RO_BINDS target: $dst" >&2; exit 2;; esac
  args+=(--ro-bind "$src" "$dst")
done
[ -n "${COLORTERM:-}" ] && args+=(--setenv COLORTERM "$COLORTERM")
[ -n "${EDITOR:-}" ] && args+=(--setenv EDITOR "$EDITOR")
# Headless runs get their own session (no access to the controlling terminal: blocks TIOCSTI injection).
[ -t 0 ] || args+=(--new-session)

# FH_EXEC lets scripts/verify-sandbox.sh run a probe command in the same sandbox instead of freehand.
exec bwrap "${args[@]}" ${FH_EXEC:-"$AG_BIN"} "$@"
