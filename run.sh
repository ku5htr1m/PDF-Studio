#!/bin/sh
set -eu
DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PY=${PDFSTUDIO_PYTHON:-/usr/bin/python3}
if ! "$PY" -c 'import fitz, tkinter; from PIL import Image, ImageTk' >/dev/null 2>&1; then
    MESSAGE="PDF Studio needs Python, Tk, PyMuPDF and Pillow. Install with:
sudo apt install python3-tk python3-fitz python3-pil python3-pil.imagetk
Optional: sudo apt install tkdnd tesseract-ocr tesseract-ocr-eng tesseract-ocr-sqi"
    printf '%s\n' "$MESSAGE" >&2
    if [ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && command -v zenity >/dev/null 2>&1; then
      zenity --error --title="PDF Studio" --text="$MESSAGE" || true
    fi
    exit 1
fi
export PYTHONPATH="$DIR${PYTHONPATH:+:$PYTHONPATH}"
exec "$PY" -m pdfstudio.app "$@"
