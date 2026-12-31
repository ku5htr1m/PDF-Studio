#!/bin/sh
set -eu
BASE=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
OUT=${1:-"$BASE/dist"}
mkdir -p "$OUT"
OUT=$(CDPATH= cd -- "$OUT" && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT HUP INT TERM
PKG="$WORK/pkg"
mkdir -p "$PKG/DEBIAN" "$PKG/usr/share/pdf-studio" "$PKG/usr/bin" "$PKG/usr/share/applications" "$PKG/usr/share/icons/hicolor/256x256/apps" "$PKG/usr/share/doc/pdf-studio-local"
cat > "$PKG/DEBIAN/control" <<'CONTROL'
Package: pdf-studio-local
Version: 1.4.0
Section: graphics
Priority: optional
Architecture: all
Depends: python3 (>= 3.10), python3-tk, python3-fitz, python3-pil, python3-pil.imagetk, tesseract-ocr, tesseract-ocr-eng, tesseract-ocr-sqi
Recommends: zenity, fonts-liberation, tkdnd
Maintainer: PDF Studio Local Project <local@localhost>
Description: Offline desktop PDF toolkit
 Split, merge, organize, export, encrypt and OCR PDF files locally.
 All processing is performed on the computer using open-source libraries.
CONTROL
cp -r "$BASE/pdfstudio" "$PKG/usr/share/pdf-studio/"
find "$PKG" -type d -name __pycache__ -exec rm -rf {} +
cp "$BASE/run.sh" "$PKG/usr/share/pdf-studio/run.sh"
cat > "$PKG/usr/bin/pdf-studio" <<'LAUNCH'
#!/bin/sh
exec /usr/share/pdf-studio/run.sh "$@"
LAUNCH
chmod 755 "$PKG/usr/bin/pdf-studio" "$PKG/usr/share/pdf-studio/run.sh"
cp "$BASE/pdf-studio.desktop" "$PKG/usr/share/applications/"
cp "$BASE/pdfstudio/icon.png" "$PKG/usr/share/icons/hicolor/256x256/apps/pdf-studio.png"
cp "$BASE/README.md" "$PKG/usr/share/doc/pdf-studio-local/"
cp -r "$BASE/LICENSES" "$PKG/usr/share/doc/pdf-studio-local/"
cp "$BASE/LICENSES/NOTICE.txt" "$PKG/usr/share/doc/pdf-studio-local/copyright"
dpkg-deb --root-owner-group -b "$PKG" "$OUT/PDF-Studio.deb"
python3 - "$BASE" "$OUT" <<'PY'
from pathlib import Path
import sys,zipfile
base,out=map(Path,sys.argv[1:])
common=["pdfstudio","LICENSES","README.md","run.sh","pdf-studio.desktop"]
for name,extra in [("PDF-Studio-Portable",[]),("PDF-Studio-Source",["tests","build.sh","TEST-RESULTS.txt"])]:
    with zipfile.ZipFile(out/(name+".zip"),"w",zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for item in common+extra:
            p=base/item
            paths=p.rglob("*") if p.is_dir() else [p]
            for f in paths:
                if f.is_file() and "__pycache__" not in f.parts and f.suffix!=".pyc":
                    z.write(f,Path(name)/f.relative_to(base))
PY
cp "$BASE/README.md" "$OUT/README.md"
