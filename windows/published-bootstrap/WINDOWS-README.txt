PDF Studio 1.4.0 for Windows 11 x64
===================================
Download and open the Setup EXE or extract the fallback ZIP and double-click
Install.cmd. Confirm installation. Internet is required during installation
for Python 3.12, PyMuPDF, Pillow and TkDND. OCR is optional and downloads
Tesseract plus English/Albanian language data. Setup installs the app for the
current Windows account under LocalAppData\PDF Studio, with Start shortcuts.
The separate Python and Tesseract installs may remain after uninstall.

New in 1.1.0: modern interface and an Update button that contacts
kamenica.net only when clicked. Made possible by Kushtrim Morina.

After setup, search Windows Start for PDF Studio. No account, API, telemetry
or internet access is needed for local PDF operations. Select Help >
Dependencies to check OCR. The app preserves original PDFs and writes new
outputs. See LINUX-README.md for feature instructions/limitations.

Uninstall: search Start for Uninstall PDF Studio, or use Settings > Apps.
The small Uninstall.cmd can remain in the app directory after removal.
Only app files and its private Python environment are deleted; shared
Python/Tesseract and your documents remain.

This is an unsigned, independently built application. Check the SHA-256
published on the download page. Organization policies or Windows reputation
checks may prevent execution. Do not turn off security controls globally.

Compatibility: x64 Windows 11, Windows PowerShell, Microsoft App Installer
(winget) if Python/Tesseract are missing. ARM64 and Windows 10 untested.
The EXE is a setup launcher with bundled source, not a fully offline Windows
binary. The package has been structurally validated on Linux; Windows
installation, interactive UI, shortcuts and OCR have not been runtime-tested
on Windows. The original PDF engine was tested on Linux. Use sample PDFs
first and report any setup errors.

Source and licenses: AGPL-3.0-or-later; install dependencies from official
sources. Source ZIP includes the setup scripts and build recipe. If sharing
the EXE publicly, provide the matching source ZIP and license alongside it.
