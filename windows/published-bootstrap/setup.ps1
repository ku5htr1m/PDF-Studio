$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Windows.Forms
$brand = 'PDF Studio Setup'
function Notify($text) {
    [void][System.Windows.Forms.MessageBox]::Show($text,$brand,'OK','Information')
}
function Confirm($text) {
    return [System.Windows.Forms.MessageBox]::Show($text,$brand,'YesNo','Question') -eq 'Yes'
}
function RunChecked($exe, $arguments) {
    & $exe @arguments
    if ($LASTEXITCODE -ne 0) { throw ('Command failed: {0} (exit {1})' -f $exe,$LASTEXITCODE) }
}
function FindPython {
    $candidate = Join-Path $env:LOCALAPPDATA 'Programs\Python\Python312\python.exe'
    if (Test-Path $candidate) { return $candidate }
    $candidate = Join-Path $env:ProgramFiles 'Python312\python.exe'
    if (Test-Path $candidate) { return $candidate }
    if (Get-Command py -ErrorAction SilentlyContinue) {
        $candidate = & py -3.12 -c 'import sys; print(sys.executable)' 2>$null
        if ($LASTEXITCODE -eq 0 -and $candidate -and (Test-Path $candidate)) { return $candidate }
    }
    return $null
}
if (-not (Confirm 'Install PDF Studio for this Windows user? Setup installs Python 3.12 and PDF libraries from Windows Package Manager and PyPI if needed. Internet is required during setup. Your PDFs are processed locally.')) { exit 0 }
$base = Join-Path $env:LOCALAPPDATA 'PDF Studio'
$version = Join-Path $base 'app-1.4.0'
$temp = Join-Path ([IO.Path]::GetTempPath()) ('PDFStudio-' + [Guid]::NewGuid().ToString('N'))
try {
    New-Item -ItemType Directory -Path $temp,$version -Force | Out-Null
    Write-Host 'Extracting bundled PDF Studio source...'
    if ($env:PDFSTUDIO_SETUP_EXE) {
        $data = [IO.File]::ReadAllBytes($env:PDFSTUDIO_SETUP_EXE)
        $n = [BitConverter]::ToUInt64($data,$data.Length-8)
        if ($n -lt 100 -or $n -gt ($data.Length-8)) { throw 'Invalid setup payload.' }
        $zip = Join-Path $temp 'payload.zip'
        $stream = [IO.File]::Create($zip)
        try { $stream.Write($data,([int]($data.Length-8-$n)),[int]$n) } finally { $stream.Dispose() }
        Expand-Archive -LiteralPath $zip -DestinationPath $temp -Force
        $source = Join-Path $temp 'payload'
    } else {
        $source = Join-Path $env:PDFSTUDIO_SETUP_DIR 'payload'
    }
    if (-not (Test-Path (Join-Path $source 'pdfstudio\app.py'))) { throw 'Cannot find PDF Studio source files.' }
    Copy-Item -LiteralPath (Join-Path $source 'pdfstudio') -Destination $version -Recurse -Force
    Copy-Item -LiteralPath (Join-Path $source 'LICENSES') -Destination $version -Recurse -Force
    Copy-Item -LiteralPath (Join-Path $source 'WINDOWS-README.txt') -Destination $version -Force
    Copy-Item -LiteralPath (Join-Path $source 'requirements.txt') -Destination $version -Force
    $python = FindPython
    if (-not $python) {
        if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw 'Windows Package Manager (winget) is missing. Install App Installer from Microsoft Store or install Python 3.12 x64 from python.org and rerun setup.' }
        Write-Host 'Installing Python 3.12 x64 (per-user)...'
        RunChecked 'winget' @('install','--id','Python.Python.3.12','--exact','--source','winget','--scope','user','--architecture','x64','--accept-package-agreements','--accept-source-agreements')
        $python = FindPython
    }
    if (-not $python) { throw 'Python installation not found. Restart setup after Python finishes.' }
    RunChecked $python @('-c','import tkinter, struct; assert struct.calcsize(chr(80)) == 8')
    $venv = Join-Path $version 'venv'
    $vp = Join-Path $venv 'Scripts\python.exe'
    if (-not (Test-Path $vp)) { RunChecked $python @('-m','venv',$venv) }
    Write-Host 'Installing PDF tools into a private virtual environment...'
    RunChecked $vp @('-m','pip','install','--disable-pip-version-check','--no-input','--only-binary=:all:','-r',(Join-Path $version 'requirements.txt'))
    Push-Location $version
    try { RunChecked $vp @('-m','pdfstudio.app','--check') } finally { Pop-Location }

    $td = Join-Path $version 'tessdata'
    if (-not (Test-Path (Join-Path $td 'eng.traineddata'))) {
        $previous = Get-ChildItem -LiteralPath $base -Directory -Filter 'app-*' | Where-Object { $_.FullName -ne $version -and (Test-Path (Join-Path $_.FullName 'tessdata\eng.traineddata')) } | Select-Object -First 1
        if ($previous) { Copy-Item -LiteralPath (Join-Path $previous.FullName 'tessdata') -Destination $version -Recurse -Force }
    }
    $ocr = $false
    if (-not (Test-Path (Join-Path $td 'eng.traineddata'))) { $ocr = Confirm 'Install optional offline OCR (English and Albanian)? This downloads Tesseract and language data. Tesseract may request administrator approval. Choose No to skip.' }
    if ($ocr) {
        try {
            $tess = Join-Path $env:ProgramFiles 'Tesseract-OCR\tesseract.exe'
            if (-not (Test-Path $tess)) {
                if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw 'winget is not available.' }
                RunChecked 'winget' @('install','--id','UB-Mannheim.TesseractOCR','--exact','--source','winget','--accept-package-agreements','--accept-source-agreements')
            }
            $td = Join-Path $version 'tessdata'
            New-Item -ItemType Directory -Force -Path $td | Out-Null
            foreach ($lang in @('eng','sqi','osd')) {
                $destination = Join-Path $td ($lang + '.traineddata')
                if (-not (Test-Path $destination)) {
                    $url = 'https://raw.githubusercontent.com/tesseract-ocr/tessdata_fast/main/' + $lang + '.traineddata'
                    Invoke-WebRequest -UseBasicParsing -Uri $url -OutFile ($destination + '.download')
                    if ((Get-Item ($destination + '.download')).Length -lt 10000) { throw 'Invalid language download.' }
                    Move-Item -LiteralPath ($destination + '.download') -Destination $destination -Force
                }
            }
        } catch { Notify ('OCR installation was not completed. The PDF editor still works. ' + $_.Exception.Message) }
    }

    $menu = Join-Path ([Environment]::GetFolderPath('Programs')) 'PDF Studio'
    New-Item -ItemType Directory -Path $menu -Force | Out-Null
    $w = New-Object -ComObject WScript.Shell
    $shortcut = $w.CreateShortcut((Join-Path $menu 'PDF Studio.lnk'))
    $shortcut.TargetPath = Join-Path $venv 'Scripts\pythonw.exe'
    $shortcut.Arguments = '-m pdfstudio.app'
    $shortcut.WorkingDirectory = $version
    $shortcut.Description = 'Offline PDF editor'
    $shortcut.Save()
    $un = Join-Path $base 'Uninstall.cmd'
    @'
@echo off
setlocal
echo This removes PDF Studio and its private dependencies. Your PDFs and shared Python/Tesseract installations are not removed.
choice /C YN /M "Uninstall PDF Studio"
if errorlevel 2 exit /b
powershell.exe -NoLogo -NoProfile -Command "$ErrorActionPreference='Stop'; $base=Join-Path $env:LOCALAPPDATA 'PDF Studio'; $menu=Join-Path ([Environment]::GetFolderPath('Programs')) 'PDF Studio'; if(Test-Path $menu){Remove-Item -LiteralPath $menu -Recurse -Force}; Remove-Item -LiteralPath 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFStudioLocal' -Force -ErrorAction SilentlyContinue; Get-ChildItem -LiteralPath $base | Where-Object Name -ne 'Uninstall.cmd' | Remove-Item -Recurse -Force; Write-Host 'PDF Studio removed. Close this window.'"
pause
'@ | Set-Content -LiteralPath $un -Encoding ASCII
    $rem = $w.CreateShortcut((Join-Path $menu 'Uninstall PDF Studio.lnk'))
    $rem.TargetPath = $un
    $rem.WorkingDirectory = $base
    $rem.Save()
    $reg = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\PDFStudioLocal'
    New-Item -Path $reg -Force | Out-Null
    New-ItemProperty -Path $reg -Name DisplayName -Value 'PDF Studio' -Force | Out-Null
    New-ItemProperty -Path $reg -Name DisplayVersion -Value '1.4.0' -Force | Out-Null
    New-ItemProperty -Path $reg -Name InstallLocation -Value $base -Force | Out-Null
    New-ItemProperty -Path $reg -Name UninstallString -Value ('cmd.exe /d /c start "" "' + $un + '"') -Force | Out-Null
    New-ItemProperty -Path $reg -Name NoModify -Value 1 -PropertyType DWord -Force | Out-Null
    New-ItemProperty -Path $reg -Name NoRepair -Value 1 -PropertyType DWord -Force | Out-Null
    # Older versions are removed only after the new one is fully installed
    Get-ChildItem -LiteralPath $base -Directory -Filter 'app-*' | Where-Object { $_.FullName -ne $version } | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
    Notify 'PDF Studio installation completed. Open PDF Studio in the Start menu. Your PDFs are processed on this computer.'
    if (Confirm 'Open PDF Studio now?') { Start-Process -FilePath (Join-Path $venv 'Scripts\pythonw.exe') -ArgumentList '-m pdfstudio.app' -WorkingDirectory $version }
    exit 0
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    Notify ('Installation did not finish. ' + $_.Exception.Message + ' You may rerun setup. No PDF documents were modified.')
    exit 1
} finally {
    if (Test-Path $temp) { Remove-Item -LiteralPath $temp -Recurse -Force -ErrorAction SilentlyContinue }
}
