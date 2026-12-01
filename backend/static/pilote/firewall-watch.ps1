# Alanbix Pilote - lets the games that the LANCommander launcher installs later through the Windows
# firewall (private networks only), so that no game asks at its first start.
#
# Alanbix Pilote puts this file in %ProgramData%\AlanbixPilote when the player agrees to the network
# step, and has Windows run it every minute as a scheduled task. "Clean this PC up" in Alanbix Pilote
# removes the task and this file. Only administrators can change what is in that folder.
#
# What it does: in each games folder of the launcher, every game folder that carries the launcher's
# mark (.lancommander) is looked at when it is new or has changed, and every quarter of an hour anyway;
# each program found there gets one rule of the group "Alanbix Pilote", like the ones made at setup.
$ErrorActionPreference = 'SilentlyContinue'
$dir = Split-Path -Parent $MyInvocation.MyCommand.Path
$config = Get-Content -LiteralPath (Join-Path $dir 'firewall-watch.json') -Raw | ConvertFrom-Json
$knownFile = Join-Path $dir 'firewall-known.txt'

# What was already seen: "P|<program>" for a program that has its rule, "G|<game folder>|<stamp>" for a
# game folder looked at in that state
$known = New-Object 'Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
if (Test-Path -LiteralPath $knownFile) { foreach ($line in [IO.File]::ReadAllLines($knownFile)) { if ($line) { [void]$known.Add($line) } } }
$before = $known.Count
$everything = (Get-Date).Minute % 15 -eq 0

# The programs of a game folder. Links to other folders are not followed: this runs with the rights of the
# system, and a link could lead anywhere on the disk.
function Get-Programs([string]$Path) {
    foreach ($item in Get-ChildItem -LiteralPath $Path) {
        if ($item.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
        if ($item.PSIsContainer) { if ($item.Name -ne '.lancommander') { Get-Programs $item.FullName } }
        elseif ($item.Extension -eq '.exe') { $item }
    }
}

# installers and helpers that come with games are not games
$junk = '^(unins|crash|unitycrashhandler|vc_?redist|dxsetup|dxwebsetup|directx|dotnet|setup|uninstall|ue4prereq|ueprereq|easyanticheat|be_|battleye|cefprocess|.*webhelper|.*crashreport)'
foreach ($folder in @($config.folders)) {
    if (-not $folder -or -not (Test-Path -LiteralPath $folder)) { continue }
    foreach ($game in Get-ChildItem -LiteralPath $folder -Directory) {
        if ($game.Attributes -band [IO.FileAttributes]::ReparsePoint) { continue }
        $mark = Get-Item -LiteralPath (Join-Path $game.FullName '.lancommander') -Force
        if (-not $mark) { continue }
        $state = "G|$($game.FullName)|$($mark.LastWriteTimeUtc.Ticks)-$($game.LastWriteTimeUtc.Ticks)"
        if (-not $known.Add($state) -and -not $everything) { continue }
        foreach ($exe in Get-Programs $game.FullName) {
            if ($exe.BaseName -match $junk) { continue }
            if (-not $known.Add("P|$($exe.FullName)")) { continue }
            $name = 'Alanbix Pilote - ' + (Split-Path (Split-Path $exe.FullName -Parent) -Leaf) + '\' + $exe.Name
            New-NetFirewallRule -DisplayName $name -Group 'Alanbix Pilote' -Direction Inbound -Program $exe.FullName -Action Allow -Profile Private, Domain | Out-Null
        }
    }
}
if ($known.Count -ne $before) { [IO.File]::WriteAllLines($knownFile, [string[]]@($known)) }
