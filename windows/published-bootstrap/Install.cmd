@echo off
setlocal
set "PDFSTUDIO_SETUP_DIR=%~dp0"
set "PDFSTUDIO_SETUP_EXE="
powershell.exe -NoLogo -NoProfile -Command "& ([ScriptBlock]::Create([IO.File]::ReadAllText((Join-Path $env:PDFSTUDIO_SETUP_DIR 'setup.ps1'))))"
if errorlevel 1 pause
