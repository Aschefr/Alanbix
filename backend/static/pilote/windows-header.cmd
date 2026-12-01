<# :
@echo off
rem Alanbix Pilote: double-click this file. It prepares this PC for the LAN.
rem Everything below the next four lines is PowerShell, readable in any text editor.
set "ALANBIX_PILOTE_FILE=%~f0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 -LiteralPath $env:ALANBIX_PILOTE_FILE)))"
exit /b
#>
