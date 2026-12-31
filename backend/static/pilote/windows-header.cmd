<# :
@echo off
rem Alanbix Pilote: double-click this file. It prepares this PC for the LAN.
rem Everything below this short block is PowerShell, readable in any text editor.
set "ALANBIX_PILOTE_FILE=%~f0"
rem Smart App Control (Windows 11), when on, blocks the game launcher and restricts PowerShell: the player is told first.
set "ALANBIX_SMART="
for /f "tokens=3" %%s in ('reg query "HKLM\SYSTEM\CurrentControlSet\Control\CI\Policy" /v VerifiedAndReputablePolicyState 2^>nul') do set "ALANBIX_SMART=%%s"
if "%ALANBIX_SMART%"=="0x1" powershell -NoProfile -ExecutionPolicy Bypass -Command "Invoke-Expression ((Get-Content -Raw -Encoding UTF8 -LiteralPath $env:ALANBIX_PILOTE_FILE) -split '#sm[a]rt#')[1]" || exit /b
set "ALANBIX_SMART="
powershell -NoProfile -ExecutionPolicy Bypass -Command "& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 -LiteralPath $env:ALANBIX_PILOTE_FILE)))"
exit /b
#>
