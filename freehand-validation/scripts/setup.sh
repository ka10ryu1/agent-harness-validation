#!/usr/bin/env bash
# Reproducible, self-contained install of Freehand for this validation directory.
# Nothing is installed outside freehand-validation/.tools and freehand-validation/.venv.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
UV_VERSION="${UV_VERSION:-0.13.8}"
PYTHON_VERSION="${PYTHON_VERSION:-3.12}"
FREEHAND_VERSION="${FREEHAND_VERSION:-0.1.1}"

TOOLS="$ROOT/.tools"
mkdir -p "$TOOLS"

# 1. uv (pinned, checksum-verified), kept local to this directory
if [ ! -x "$TOOLS/uv" ] || ! "$TOOLS/uv" --version | grep -q "$UV_VERSION"; then
  tgz="uv-x86_64-unknown-linux-gnu.tar.gz"
  base="https://github.com/astral-sh/uv/releases/download/$UV_VERSION"
  tmp="$(mktemp -d)"
  curl -fsSL -o "$tmp/$tgz" "$base/$tgz"
  curl -fsSL -o "$tmp/$tgz.sha256" "$base/$tgz.sha256"
  (cd "$tmp" && sha256sum -c "$tgz.sha256")
  tar -xzf "$tmp/$tgz" -C "$tmp"
  install -m 0755 "$tmp/uv-x86_64-unknown-linux-gnu/uv" "$TOOLS/uv"
  rm -rf "$tmp"
fi

# Keep uv's Python, cache and config inside this directory (no changes to ~)
export UV_PYTHON_INSTALL_DIR="$TOOLS/python"
export UV_CACHE_DIR="$TOOLS/uv-cache"
export UV_NO_CONFIG=1

# 2. A managed CPython and a venv with a pinned Freehand from PyPI
"$TOOLS/uv" python install "$PYTHON_VERSION"
"$TOOLS/uv" venv --python "$PYTHON_VERSION" --python-preference only-managed "$ROOT/.venv" --allow-existing
"$TOOLS/uv" pip install --python "$ROOT/.venv/bin/python" "freehand-ai==$FREEHAND_VERSION" pytest

# 3. Record what was installed
{
  echo "date: $(date -Iseconds)"
  echo "uv: $("$TOOLS/uv" --version)"
  echo "python: $("$ROOT/.venv/bin/python" --version)"
  "$TOOLS/uv" pip freeze --python "$ROOT/.venv/bin/python"
} > "$ROOT/versions.lock.txt"
cat "$ROOT/versions.lock.txt"
