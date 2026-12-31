# Published Windows bootstrap (1.4.0)

These are the installer and build scripts from the 1.4.0 source ZIP on
Kamenica.Net. The shared application, fonts, licenses and tests live at the
repository root. To reconstruct the original layout, make a payload directory
beside these scripts and copy pdfstudio/, LICENSES/, tests/, requirements.txt,
LINUX-USAGE.md (rename to LINUX-README.md) and WINDOWS-README.txt into it.
The script build_windows.py uses GNU as, ld and objcopy to build the legacy
launcher on Linux. This is distinct from the standard Windows CI installer.
The legacy installer is unsigned and requires internet during setup.
