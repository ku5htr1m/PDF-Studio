# PDF Studio 1.0 — Linux Mint
An original offline desktop PDF toolkit. No accounts, telemetry, API calls,
subscriptions or network connections are made by the application. It operates
on your local files and launches only local Tesseract for OCR.

## Install (recommended)
Target: Linux Mint 22.x on x86-64 (Ubuntu 24.04 base). Mint 21.x may work,
but its PyMuPDF/Pillow versions are older and have not been tested.

Download PDF-Studio.deb, open a Terminal in your Downloads folder and run:

    sudo apt install ./PDF-Studio.deb

Alternatively open the DEB with your graphical package installer. Open the
Linux Mint application menu and search for **PDF Studio**. You can also run:

    pdf-studio
    pdf-studio --check

The installation may need an internet connection ONCE to obtain missing system
packages. The application itself needs no network access. The package declares
the core dependencies and recommends the local OCR language packs and TkDND.
Ubuntu package names have been checked for the Mint 22 base. If apt cannot
find a package, check that the Mint Ubuntu Universe repository is enabled;
do not install packages from random sites.

Optional features, if not already installed:

    sudo apt install tkdnd tesseract-ocr tesseract-ocr-eng tesseract-ocr-sqi

Check Tools > Dependencies. Supported OCR choices appear only when their language
data is installed. English = eng; Albanian = sqi; combined = eng+sqi.

Uninstall the installed application:

    sudo apt remove pdf-studio-local

Your documents are not removed.

## Portable version (no system-wide app installation)
Extract PDF-Studio-Portable.zip. First ensure system dependencies exist:

    sudo apt install python3-tk python3-fitz python3-pil python3-pil.imagetk
    sudo apt install tkdnd tesseract-ocr tesseract-ocr-eng tesseract-ocr-sqi

From the extracted PDF-Studio-Portable folder:

    bash run.sh

A file manager may also allow running run.sh after marking it executable.
The portable ZIP contains the application and does not include an entire
Python/Linux runtime. If dependencies already exist, this works offline
without installing the application or obtaining root access.
For a separately provisioned Python environment, set PDFSTUDIO_PYTHON to
the absolute path of its Python executable.

## Working with PDFs
1. Click Open / add files and choose one or several PDF or image files.
   Each additional file appends pages to the working project (merge).
   TIFF and animated/multi-frame images can import as multiple pages.
2. Click a page to select it. Ctrl-click toggles selection; Shift-click
   selects a range. Select range accepts e.g. 1-3, 5, 9-12. Selection
   follows the project's order, not the typed range order.
3. Drag selected thumbnails to reorder, or use Move earlier/later.
   Rotate, duplicate, delete and crop operate on selected pages.
4. Save full PDF writes the complete project to a new PDF. Extract selected
   writes one PDF of only selected pages. Split into files creates one PDF
   per page or consecutive groups of a configurable size.
5. Preview shows the first selected page; use +, − and Fit to zoom.
6. Export images makes individual JPEG or PNG files with adjustable DPI.
7. For actions that offer selected/all scope, select Yes for selection,
   No for all pages, or Cancel. If none are selected, all pages are used.
8. Use Undo/Redo to reverse project changes (up to 80 checkpoints).
   Exported files are not undone; they are separate files.

PDF forms, outlines/bookmarks, internal page links, attachments, signatures,
accessibility structure and layers may not be retained by page rebuilding.
Page content, basic annotations and ordinary text normally survive structural
operations. Opening a password-protected PDF requires a valid password.
New PDF exports are unencrypted unless you select Protect PDF; AES-256 uses
the password you supply. Save unlocked PDF is for authorized documents you
can open with their correct password. Never use this as a secure redaction tool:
cropping changes the visible page bounds and does not erase underlying content.

## Scan and document tools
- **Compress PDF:** lossless PDF rewriting (size may increase on already
  optimized documents); raster compression is lossy and removes text/vector
  structure, with DPI and JPEG quality settings.
- **Deskew:** estimates small rotation angles (±7 degrees) from text lines.
  This is a heuristic, not perspective correction. Use a copy and inspect.
  It rasterizes pages; edge content can be clipped during rotation.
- **OCR:** local Tesseract creates image-based searchable PDFs, optionally
  deskewing first. Existing vector text and interactive structures are not
  preserved by OCR. Verify recognition, especially names and Albanian letters.
  OCR has no cloud service or accuracy guarantee.
- **Remove blank pages:** finds low-ink pages, shows the proposed page numbers,
  and asks for confirmation. Review carefully (faint scans can be misclassified).
- **Crop:** margins in PDF points (72 points/inch), relative to the
  original unrotated visible box. Reset crop reverses the change.
- **Page numbers / watermark:** numbers the export from 1. Short Latin
  watermark text is supported. The numbering/watermark is added as content.
- **Metadata:** editable title, author, subject, keywords, creator, producer.
- **Batch:** split into pages, lossless compression, PNG export, English or
  Albanian OCR. Each PDF gets a unique output folder; encrypted PDFs are
  skipped and reported. Multiple separate operations can be run consecutively.
- **Themes & language:** button switches light/dark; EN / SQ switches menus
  and primary controls to Albanian. Some technical messages, help and error
  strings remain English.

The project is held in memory until exported. No autosave. No source file is
overwritten; save to a new filename. Other existing output files can be
replaced only after the file chooser permits it. Batch and multi-file exports
generate unique names. OCR creates local temporary images and removes the
temporary directory on ordinary completion; crash/power loss can leave temp
files. Long exports run in a background thread but cannot be cancelled midway.
Large PDFs may consume substantial memory. Close the project when finished.

## Source code
Extract PDF-Studio-Source.zip. It includes the source, tests,
package-building script, icon, notices and instructions. Use:

    bash run.sh
    /usr/bin/python3 -m unittest discover -s tests -v
    bash build.sh

The build script creates the .deb and both ZIP archives under the chosen
output directory (default dist). Needs dpkg-deb and Python 3. No network build.
Dependencies are distributed separately by the Linux package manager.
The application is AGPL-3.0-or-later; see LICENSES. You are free to modify it
and keep it independent of any service.

## Testing / limitations
12 core engine tests passed using Python 3.12, PyMuPDF 1.26.6, Pillow 13,
and Tesseract English on a Debian 13 build environment. Core tested:
range parsing, extraction/merge, split, page edit history, crop/rotation,
image import/export, encryption/decryption, metadata/stamps, blank detection,
lossless and raster compression, deskew and English OCR.
The desktop GUI could not be launched in this environment because the local
X display is unavailable and socket creation is prohibited. Linux Mint
installation, drag-and-drop, interactive UI, and Albanian language data were
not runtime-tested here. Try the package with noncritical sample files first.
Do not treat the engine tests as a guarantee that the application is bug-free.

## Udhëzime të shkurtra (shqip)
Shkarko skedarin DEB dhe instaloje me komandën:

    sudo apt install ./PDF-Studio.deb

Hap PDF Studio nga menyja e Linux Mint. Për OCR në shqip dhe anglisht:

    sudo apt install tesseract-ocr tesseract-ocr-sqi tesseract-ocr-eng

Zgjidh EN / SQ për gjuhën shqipe. Hap dokumentet, përzgjidh faqet dhe
ruaj një PDF të ri. Programi nuk i ndryshon dokumentet origjinale dhe nuk
dërgon skedarë në internet. Disa mesazhe teknike mbeten në anglisht.
