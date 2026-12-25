# PDF Studio
An offline desktop PDF toolkit by the PDF Studio project at Kamenica.Net.
The code is licensed under AGPL-3.0-or-later. Existing releases and their
source archives are available at [Kamenica.Net](https://kamenica.net/?lang=en&view=programs).

**Status:** early release. The 1.0.2 Windows build is a new unsigned,
unverified packaging candidate, not yet a supported signed release.

## Features
Split, merge, extract, reorder, rotate, duplicate, delete and crop PDF pages;
visual thumbnails, JPG/PNG import/export, compression, blank-page detection,
deskewing, numbering, watermarks, metadata, password protection, batch
processing, and English/Albanian OCR when Tesseract is installed. The editor
runs locally and does not send PDF content to online services.

## Windows 11 x64
The planned release uses a standard Inno Setup installer and an onedir
PyInstaller bundle; Python libraries are included. No custom executable
loader is used, and installation and ordinary PDF editing require no
internet. Install optional OCR separately if desired:
`winget install --id UB-Mannheim.TesseractOCR --exact`
Install English and Albanian language data using the Tesseract installer
or the upstream Tesseract language files. Tools > Dependencies lists
available languages. Uninstall through Settings > Apps or Start menu.
The installer will not be published as a signed release until it is tested
on Windows and signing approval has been obtained.

## Linux Mint
See [Linux usage and build guide](LINUX-USAGE.md). Install distro dependencies
and run `bash run.sh` or `bash build.sh`. Builds from this repository use
version 1.0.2; the older guide describes release 1.0.0.

## Development and building
1. Create a Python virtual environment on the target operating system.
2. Install `requirements.txt`.
3. Execute `python -m unittest discover -s tests -v`.
4. Run `python -m pdfstudio.app`.
5. On Windows (Python 3.12 x64 and Inno Setup 6 installed), run
   `./windows/build.ps1` from PowerShell. GitHub Actions provides a
   workflow-dispatch Windows build. Download its unsigned artifact for
   QA before submitting to a signing service.

## Code signing policy
The project intends to apply to SignPath Foundation; it is **not yet
accepted or signed**. See [draft code signing policy](CODE_SIGNING.md).
Do not disable operating-system security protections to run an unsigned
installer. Security issues and release problems may be reported using
GitHub issues or the public Kamenica.Net contact address.

## Privacy
See [PRIVACY.md](PRIVACY.md). No telemetry, analytics or cloud PDF processing.

## Limitations
The editor rebuilds PDFs; forms, internal links, outlines, signatures,
layers and accessibility structures are not guaranteed to survive. Cropping
is not redaction. OCR and blank-page detection are heuristic. Some
technical messages are in English. Tests verify the processing engine;
interactive Windows QA and signing validation remain to be performed.
