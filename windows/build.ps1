# Build from repository root using Windows x64 Python 3.12 and Inno Setup 6.
$ErrorActionPreference='Stop'
Set-Location (Split-Path $PSScriptRoot -Parent)
function Check-Exit { if ($LASTEXITCODE -ne 0) { throw "Tool failed: $LASTEXITCODE" } }

python -c "import struct; assert struct.calcsize('P') == 8"
Check-Exit
python -m pip install --disable-pip-version-check -r requirements.txt -r windows/requirements-build.txt
Check-Exit
python -m unittest discover -s tests -v
Check-Exit

# onedir avoids runtime extraction of the Python executable and libraries.
# No custom PE loader and no embedded PowerShell command.
python -m PyInstaller --noconfirm --clean --onedir --windowed --name PDFStudio `
    --paths . --icon pdfstudio/icon.ico --version-file windows/version_info.txt `
    --collect-all pymupdf --collect-all tkinterdnd2 `
    --add-data 'pdfstudio/icon.png;pdfstudio' --add-data 'pdfstudio/fonts;pdfstudio/fonts' windows/launcher.py
Check-Exit

# Test launch the GUI-independent check from the actual frozen executable.
$p=Start-Process -FilePath (Join-Path $PWD 'dist\PDFStudio\PDFStudio.exe') -ArgumentList '--check' -Wait -PassThru
if ($p.ExitCode -ne 0) { throw "Frozen app dependency check failed: $($p.ExitCode)" }

$iscc = Get-Command ISCC.exe -ErrorAction SilentlyContinue
if ($iscc) { $compiler=$iscc.Source }
else {
    $compiler=Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'
    if (!(Test-Path $compiler)) { throw "Install Inno Setup 6 first." }
}
& $compiler windows/PDFStudio.iss
Check-Exit
Get-ChildItem release/*.exe | Get-FileHash -Algorithm SHA256
