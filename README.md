# PDF Studio 1.4.0 — Linux Mint and Windows 11
An original desktop PDF toolkit. No accounts, telemetry or subscriptions. The
only network connection is the Update button, when you click it. It operates
on your local files and launches only local Tesseract for OCR.

## Windows 11 x64
The matching public source was retrieved from [Kamenica.Net](https://kamenica.net/?lang=en&view=programs).
The site installer is a Python bootstrap; its recipe and instructions are kept in
[windows/published-bootstrap](windows/published-bootstrap/README.md).
The GitHub Actions workflow builds a separate standard unsigned Inno Setup
installer using a bundled PyInstaller application (including the Inter fonts).
Install optional Tesseract and English/Albanian language data locally for OCR.
See [code signing policy](CODE_SIGNING.md) and [privacy policy](PRIVACY.md).
Do not disable Windows security protections to run unsigned builds.

## What is new in 1.4.0
- Recognise text (in Edit page): reads pages whose letters are pictures or
  drawn shapes, so lines can be changed. Only the changed words are redrawn, in
  a similar standard font. Drawn letters are removed from the page; letters in a
  picture are covered with the colour around them and stay underneath. Check
  the recognised words. Runs on your computer with Tesseract.

## What is new in 1.3.1
- Drag the handle beside the preview to resize it; double-click it for the
  usual size. The width is remembered.

## What is new in 1.3.0
- Merge selected: saves the selected pages as one PDF, in page order or in the
  order you clicked them (Ctrl+click).
- Organize: a full-window view to arrange pages or whole files by dragging,
  move to start or end, reverse the order and add blank pages.

## What is new in 1.2.1
- Changed text keeps the style of the original letters more reliably.

## What is new in 1.2.0
- Merge PDFs button: choose files, then save them as one PDF or arrange first.
- Edit page: click a line of text to change or delete it, add new text, or
  erase an area. Undo works; source files are never changed. Changed text uses
  a similar standard font, one line at a time, so text does not flow to the
  next line. Scans have no editable text. Fillable form fields are not edited.

## What is new in 1.1.1
- On Linux, opening and saving use the desktop's own file window (zenity).
- Questions, passwords, options and messages use the modern design.
- Slightly larger button text.

## What is new in 1.1.0
- New modern interface (light and dark). The previous plain interface is still
  available with: pdf-studio --classic. It also opens by itself if the modern
  one cannot be drawn.
- Update button: contacts kamenica.net ONLY when clicked, shows what is new,
  and installs only after you confirm. The download must match the published
  size and SHA-256. Documents and their names are never sent.
- Language and theme are remembered. Kamenica.Net link and About window.
- Made possible by Kushtrim Morina, Kamenica.Net.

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
The interface was exercised with a stand-in for the Tk window toolkit:
painting, clicks, selection, drag reorder, zoom, dialogs, and the update checks
(wrong size, wrong checksum, wrong address, offline). Version 1.1.0 was
opened by its owner on Linux Mint; later versions have not been run on a
real desktop by the builder; the page editing code was tested with the
real PyMuPDF 1.26.3, but not with the older version in Linux Mint, and the Windows build has not been run on Windows. The PDF engine is unchanged
from 1.0.1; its tests were not repeated for this build. Try sample files first.

## Udhëzime të shkurtra (shqip)
Shkarko skedarin DEB dhe instaloje me komandën:

    sudo apt install ./PDF-Studio.deb

Hap PDF Studio nga menyja e Linux Mint. Për OCR në shqip dhe anglisht:

    sudo apt install tesseract-ocr tesseract-ocr-sqi tesseract-ocr-eng

Zgjidh EN / SQ për gjuhën shqipe. Hap dokumentet, përzgjidh faqet dhe
ruaj një PDF të ri. Programi nuk i ndryshon dokumentet origjinale dhe nuk
dërgon skedarë në internet. Disa mesazhe teknike mbeten në anglisht.
