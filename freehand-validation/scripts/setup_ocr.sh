#!/usr/bin/env bash
# Test 4 (AI-OCR) toolchain, installed WITHOUT root inside this directory:
#   .tools/ocr/root      Poppler, Tesseract 5 (+jpn, jpn_vert, eng, osd), Japanese fonts: Ubuntu .debs fetched with
#                        `apt-get download` (apt verifies their hashes against the signed archive index) and unpacked
#                        with `dpkg -x`. Only packages that the host does not already have are fetched.
#   .tools/ocr/bin       wrappers (pdftoppm, pdftotext, pdfimages, pdfinfo, tesseract, ...) that set LD_LIBRARY_PATH /
#                        TESSDATA_PREFIX for the unpacked libraries only
#   .tools/ocr-venv      Python for the AGENT (mounted read-only in the sandbox when FH_OCR=1): PyMuPDF, Pillow,
#                        OpenCV (headless), NumPy, pytesseract, jsonschema
#   .tools/gen-venv      Python for the HOST side (generator, ground-truth check, evaluator; never mounted): ReportLab,
#                        PyMuPDF, Pillow, OpenCV, NumPy, jsonschema
# Versions are written to versions.ocr.lock.txt. Nothing here sends data anywhere; no OCR API is used.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
T="$ROOT/.tools"; OCR="$T/ocr"; UV="$T/uv"; PY_VER="${PYTHON_VERSION:-3.12}"
export UV_CACHE_DIR="$T/uv-cache" UV_PYTHON_INSTALL_DIR="$T/python"
[ -x "$UV" ] || { echo "run scripts/setup.sh first (needs $UV)" >&2; exit 1; }

WANT=(poppler-utils tesseract-ocr tesseract-ocr-jpn tesseract-ocr-jpn-vert tesseract-ocr-eng tesseract-ocr-osd
      fonts-ipaexfont-gothic fonts-ipaexfont-mincho fonts-mplus fonts-seto fonts-klee)

mkdir -p "$OCR/debs" "$OCR/root" "$OCR/bin"
# 1. resolve the packages to unpack: every requested package (the wrappers, the version record and the generator's
#    fonts all use the private copy under .tools/ocr/root, even if the host has the package), plus those of their
#    dependencies that the host does not have
mapfile -t NEED < <(python3 - "${WANT[@]}" <<'EOF'
import subprocess, sys
def installed(p):
    r = subprocess.run(["dpkg-query", "-W", "-f=${Status}", p], capture_output=True, text=True)
    return "install ok installed" in r.stdout
top = set(sys.argv[1:])
seen, need, stack = set(), [], list(sys.argv[1:])
while stack:
    p = stack.pop()
    if p in seen: continue
    seen.add(p)
    if installed(p) and p not in top: continue
    out = subprocess.run(["apt-cache", "show", "--no-all-versions", p], capture_output=True, text=True).stdout
    if not out: sys.exit(f"package not found: {p}")
    need.append(p)
    for line in out.splitlines():
        if line.startswith(("Depends:", "Pre-Depends:")):
            for alt in line.split(":", 1)[1].split(","):
                cands = [a.strip().split()[0].split(":")[0] for a in alt.split("|")]
                if not any(installed(c) for c in cands): stack.append(cands[0])
print("\n".join(sorted(need)))
EOF
)
echo "fetching ${#NEED[@]} packages: ${NEED[*]}"
# 2. download (hash-verified by apt) and unpack without installing
(cd "$OCR/debs" && apt-get download "${NEED[@]}")
for d in "$OCR"/debs/*.deb; do dpkg -x "$d" "$OCR/root"; done

# 3. wrappers: the unpacked libraries are visible to these programs only (no global LD_LIBRARY_PATH)
LIBS="$OCR/root/usr/lib/x86_64-linux-gnu:$OCR/root/usr/lib"
TESSDATA="$(dirname "$(find "$OCR/root/usr/share" -name jpn.traineddata | head -1)")"
[ -n "$TESSDATA" ] || { echo "jpn.traineddata not found" >&2; exit 1; }
for b in pdftoppm pdftotext pdfimages pdfinfo pdffonts pdftocairo pdfseparate pdfunite tesseract; do
  [ -x "$OCR/root/usr/bin/$b" ] || continue
  cat > "$OCR/bin/$b" <<EOF
#!/bin/sh
LD_LIBRARY_PATH="$LIBS\${LD_LIBRARY_PATH:+:\$LD_LIBRARY_PATH}" TESSDATA_PREFIX="$TESSDATA" exec "$OCR/root/usr/bin/$b" "\$@"
EOF
  chmod 755 "$OCR/bin/$b"
done

# 4. Python environments (exact pins; change here to upgrade)
AGENT_PKGS=(pymupdf==1.26.5 pillow==12.0.0 opencv-python-headless==4.12.0.88 numpy==2.2.6 pytesseract==0.3.13 jsonschema==4.25.1)
GEN_PKGS=(reportlab==4.4.4 pymupdf==1.26.5 pillow==12.0.0 opencv-python-headless==4.12.0.88 numpy==2.2.6 jsonschema==4.25.1)
for v in ocr-venv gen-venv; do [ -x "$T/$v/bin/python" ] || "$UV" venv --python "$PY_VER" "$T/$v"; done
"$UV" pip install --python "$T/ocr-venv/bin/python" "${AGENT_PKGS[@]}"
"$UV" pip install --python "$T/gen-venv/bin/python" "${GEN_PKGS[@]}"

# 5. record versions
{
  echo "date: $(date -Iseconds)"
  echo "## unpacked Ubuntu packages (.tools/ocr/root)"
  for d in "$OCR"/debs/*.deb; do dpkg-deb -f "$d" Package Version | paste -sd' '; done
  echo "## tools"
  "$OCR/bin/tesseract" --version 2>&1 | head -1
  echo "tesseract languages: $("$OCR/bin/tesseract" --list-langs 2>/dev/null | tail -n +2 | paste -sd' ')"
  "$OCR/bin/pdftoppm" -v 2>&1 | head -1
  echo "## .tools/ocr-venv (agent)"; "$UV" pip freeze --python "$T/ocr-venv/bin/python"
  echo "## .tools/gen-venv (host: generator / evaluator)"; "$UV" pip freeze --python "$T/gen-venv/bin/python"
} > "$ROOT/versions.ocr.lock.txt"
cat "$ROOT/versions.ocr.lock.txt"
