<#
    Alanbix Pilote (Windows) - prepares this PC for a LAN run with Alanbix and LANCommander.

    Alanbix hands this file out with its own address and a one-time code already filled in.
    What it does, in order:
      1. trades the code with Alanbix for the player's LANCommander session and the games of their tournaments;
      2. with the player's agreement, sets the network up for the LAN (see below);
      3. installs the LANCommander launcher from the LAN's server (in the user's profile);
      4. signs the launcher in and has it install those games.
    It tells Alanbix where it is, so the player's "My games" page follows along.

    The network step is the only one that asks for administrator rights, and only after the player agreed
    to the list of changes shown in the window: the other network cards are switched off (games look for
    matches on the wrong one otherwise), the LAN card gets its address automatically, NetBIOS is turned
    off on it, its network becomes "Private", and the firewall lets the launcher and the games in.
    The state before is saved, and the cleaning offered after the LAN restores it (it can also remove the
    launcher and the games it installed). The network step follows Auto_LAN,
    a friend's LAN kit proven at real LAN parties, with its author's agreement.
#>
param(
    [string]$InstallRoot,   # where the launcher goes (default: %LOCALAPPDATA%\LANCommander\LANCommander.Launcher)
    [string]$GamesDir,      # games folder; given, no question is asked
    [string]$ZipsDir,       # folder of game zips the player already has; the window also lets them choose it
    [switch]$NoShortcut,    # tests: no shortcut on the Desktop, no lancommander:// links declared to Windows
    [string]$Capture,       # tests: saves a picture of the window once the work ends, then closes
    [string]$CapturePanel,  # tests: saves a picture of the network agreement panel, then answers 'apply'
    [switch]$KeepConsole,   # tests: leaves the console window visible
    [string]$PageFile,      # tests: the address of the page where the player agrees goes to this file, no browser is opened
    [switch]$Simulation,    # tests: the network step lists what it would change and changes nothing
    [string]$NetworkServer, # tests: plan the network step as if the LAN's server were at this address
    [string]$NetworkAnswer, # tests: 'apply' or 'skip', instead of asking in the window
    [string]$NetworkKeep,   # tests: names of cards to leave on, separated by '|', as if the player had unticked them
    [switch]$ShowDetails,   # tests: opens the detail of the changes before the picture
    [string]$Cleanup,       # tests: once the work ends, cleans up with these boxes ticked ('network|launcher|games');
                            #        the picture of the panel goes to <Capture>.cleanup.png
    [string]$ShareOn,       # tests: shares games on this address only (127.0.0.1), whatever the firewall says
    [string]$ScriptFile,    # this very file, when it was not started by its own .cmd header
    # The part that runs as administrator (started by the window, never by hand)
    [string]$NetworkTask,   # 'Serve' (waits for requests) or 'Undo'
    [string]$NetworkDir,    # folder the window and that part exchange requests and results in
    [int]$ParentPid
)

$ErrorActionPreference = 'Stop'
$AlanbixUrl = '__ALANBIX_URL__'
$Code = '__CODE__'
# Between the two smart marks: what the .cmd header also runs alone, before anything else, on a PC where Smart App
# Control is on. Windows then keeps PowerShell in its constrained mode: plain commands only there (no .NET call).
#smart#
$Lang = '__LANG__'

# ------------------------------------------------------------------ texts
#__TEXTS__# the texts (fr, en, es) live in texts.ps1; Alanbix puts them here when it hands this file out
if (-not $Texts.ContainsKey($Lang)) { $Lang = (Get-Culture).TwoLetterISOLanguageName }
if (-not $Texts.ContainsKey($Lang)) { $Lang = 'en' }
$T = $Texts[$Lang]
if ($env:ALANBIX_SMART) {
    # Alanbix Pilote never changes this protection: it says what it does, opens the Windows page, and the player decides
    $policy = 'HKLM:\SYSTEM\CurrentControlSet\Control\CI\Policy'
    Write-Host ''
    Write-Host "  $($T.smart_title)" -ForegroundColor Yellow
    foreach ($line in $T.smart_why, $T.smart_how, $T.smart_after) { Write-Host ''; Write-Host "  $line" }
    $restricted = "$($ExecutionContext.SessionState.LanguageMode)" -ne 'FullLanguage'   # going on would only fail
    while ($true) {
        Write-Host ''
        $answer = Read-Host "  $(if ($restricted) { $T.smart_ask } else { $T.smart_ask_go_on })"
        if ($answer -eq 'q') { exit 1 }
        if ($answer -eq 'c' -and -not $restricted) { break }
        if ((Get-ItemProperty -LiteralPath $policy -ErrorAction SilentlyContinue).VerifiedAndReputablePolicyState -ne 1) { break }
        if ($answer -eq '') { Start-Process 'windowsdefender://appbrowser' }
    }
    exit 0
}
#smart#

# The rules of the PC's own firewall (Name, and Rule: "|Action=...|Name=...|"), read in the registry: quick, and
# allowed without administrator rights, where Get-NetFirewallRule is refused to the window (seen in a Windows VM).
function Get-FirewallRules {
    $rules = Get-ItemProperty -LiteralPath 'HKLM:\SYSTEM\CurrentControlSet\Services\SharedAccess\Parameters\FirewallPolicy\FirewallRules' -ErrorAction SilentlyContinue
    if (-not $rules) { return @() }
    @($rules.PSObject.Properties | Where-Object { "$($_.Value)" -like 'v2.*' } | ForEach-Object { [pscustomobject]@{ Name = $_.Name; Rule = "|$($_.Value)|" } })
}
# The inbound Block rules Windows keeps on Windows PowerShell, which this script runs in: a "Cancel" on the
# firewall's question about it once left them, and they win over the sharing rule.
function Get-PowerShellBlocks($Rules = (Get-FirewallRules)) {
    @($Rules | Where-Object {
        $rule = $_.Rule
        $rule -match '\|Action=Block\|' -and $rule -match '\|Active=TRUE\|' -and $rule -match '\|Dir=In\|' -and
            $rule -match '\|App=[^|]*\\WindowsPowerShell\\v1\.0\\powershell\.exe\|'
    } | ForEach-Object Name)
}
# Is the sharing rule the network step sets (see Set-LanNetwork) there, and on?
function Test-ShareRule($Rules = (Get-FirewallRules)) {
    [bool](@($Rules | Where-Object {
        $rule = $_.Rule
        $rule -match '\|Action=Allow\|' -and $rule -match '\|Active=TRUE\|' -and $rule -match '\|Name=Alanbix Pilote - partage\|'
    }).Count)
}

# ================================================================== the network part (administrator)
if ($NetworkTask) {
    $FirewallGroup = 'Alanbix Pilote'
    $SharePort = 47200   # the same as AlanbixPilote.Relay.SharePort
    $stateDir = if ($Simulation) { $NetworkDir } else { Join-Path $env:ProgramData 'AlanbixPilote' }
    $stateFile = Join-Path $stateDir 'network-state.json'
    $script:Log = New-Object Collections.Generic.List[string]

    # Every change goes through here, said in the player's language (the window shows the list on request):
    # in simulation it is only listed
    function Invoke-System([string]$What, [scriptblock]$Do) { $script:Log.Add($What); if (-not $Simulation) { & $Do } }
    function Read-State { if (Test-Path -LiteralPath $stateFile) { Get-Content -LiteralPath $stateFile -Raw | ConvertFrom-Json } }
    $WatchTask = 'Alanbix Pilote - pare-feu des jeux'
    # The script that task runs (firewall-watch.ps1, put here by Alanbix when it hands this file out)
#__WATCH__#
    # The folder of the saved state also holds what a task run by the system reads. Anyone may create a folder
    # under ProgramData: whoever made this one first, only administrators may write in it from now on.
    function Protect-StateDir {
        New-Item -ItemType Directory -Force -Path $stateDir | Out-Null
        if ($Simulation) { return }
        & icacls $stateDir /setowner '*S-1-5-32-544' /T /C /Q | Out-Null
        & icacls $stateDir /inheritance:r /grant:r '*S-1-5-32-544:(OI)(CI)F' '*S-1-5-18:(OI)(CI)F' '*S-1-5-32-545:(OI)(CI)RX' /C /Q | Out-Null
        & icacls (Join-Path $stateDir '*') /reset /T /C /Q | Out-Null
    }
    function Write-State($State) {
        Protect-StateDir
        $State | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $stateFile -Encoding UTF8
    }
    function Add-ToState([string]$List, [string[]]$Values) {
        $state = Read-State
        if (-not $state) { return }
        $state.$List = @(@($state.$List) + $Values | Where-Object { $_ } | Select-Object -Unique)
        Write-State $state
    }
    $netbt = 'HKLM:\SYSTEM\CurrentControlSet\Services\NetBT\Parameters'

    function Set-LanNetwork($Request) {
        $lan = Get-NetAdapter -InterfaceIndex ([int]$Request.lanIndex)
        $idx = $lan.ifIndex
        if (-not (Read-State)) {
            # Saved once: a second run must not take the LAN settings for the player's own
            $ipif = Get-NetIPInterface -InterfaceIndex $idx -AddressFamily IPv4
            Write-State ([ordered]@{
                Date = (Get-Date).ToString('s'); Adapter = $lan.Name; Index = $idx; Guid = "$($lan.InterfaceGuid)"; Dhcp = "$($ipif.Dhcp)"
                AutomaticMetric = "$($ipif.AutomaticMetric)"; Metric = [int]$ipif.InterfaceMetric
                Addresses = @(Get-NetIPAddress -InterfaceIndex $idx -AddressFamily IPv4 -ErrorAction SilentlyContinue |
                              Where-Object { $_.PrefixOrigin -eq 'Manual' } | ForEach-Object { @{ IP = $_.IPAddress; Prefix = $_.PrefixLength } })
                Gateway = @(Get-NetRoute -InterfaceIndex $idx -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | ForEach-Object NextHop)
                StaticDns = @("$((Get-ItemProperty "HKLM:\SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces\$($lan.InterfaceGuid)" -ErrorAction SilentlyContinue).NameServer)" -split '[,\s]+' | Where-Object { $_ })
                Category = "$((Get-NetConnectionProfile -InterfaceIndex $idx -ErrorAction SilentlyContinue | Select-Object -First 1).NetworkCategory)"
                NetbiosOptions = (Get-ItemProperty "$netbt\Interfaces\Tcpip_$($lan.InterfaceGuid)" -ErrorAction SilentlyContinue).NetbiosOptions
                EnableLMHOSTS = (Get-ItemProperty $netbt -ErrorAction SilentlyContinue).EnableLMHOSTS
                DisabledAdapters = @(); DisabledBlockRules = @()
            })
        }
        foreach ($name in @($Request.disable)) {
            if (-not $name -or $name -eq $lan.Name) { continue }
            Invoke-System ($T.log_adapter_off -f $name) {
                try { Disable-NetAdapter -Name $name -Confirm:$false -ErrorAction Stop }
                catch { Start-Process netsh -ArgumentList 'interface', 'set', 'interface', "name=`"$name`"", 'admin=disabled' -Wait -WindowStyle Hidden }
                Add-ToState 'DisabledAdapters' @($name)
            }
        }
        if ($Request.dhcp) {
            Invoke-System ($T.log_dhcp -f $lan.Name) {
                Get-NetRoute -InterfaceIndex $idx -DestinationPrefix '0.0.0.0/0' -ErrorAction SilentlyContinue | Remove-NetRoute -Confirm:$false -ErrorAction SilentlyContinue
                Get-NetIPAddress -InterfaceIndex $idx -AddressFamily IPv4 -ErrorAction SilentlyContinue | Where-Object PrefixOrigin -eq 'Manual' | Remove-NetIPAddress -Confirm:$false -ErrorAction SilentlyContinue
                Set-NetIPInterface -InterfaceIndex $idx -AddressFamily IPv4 -Dhcp Enabled
            }
        }
        Invoke-System ($T.log_dns -f $lan.Name) { Set-DnsClientServerAddress -InterfaceIndex $idx -ResetServerAddresses }
        # A game's search for matches leaves by the card with the lowest metric: the LAN's card, not a virtual one
        Invoke-System ($T.log_metric -f $lan.Name) { Set-NetIPInterface -InterfaceIndex $idx -AddressFamily IPv4 -InterfaceMetric 1 }
        # NetBIOS gets in the way of games finding matches by broadcast
        Invoke-System ($T.log_netbios -f $lan.Name) {
            $key = "$netbt\Interfaces\Tcpip_$($lan.InterfaceGuid)"
            if (-not (Test-Path $key)) { New-Item -Path $key -Force | Out-Null }
            Set-ItemProperty -Path $key -Name NetbiosOptions -Value 2 -Type DWord
            Set-ItemProperty -Path $netbt -Name EnableLMHOSTS -Value 0 -Type DWord
        }
        Invoke-System ($T.log_renew -f $lan.Name) { Start-Process ipconfig -ArgumentList '/renew', "`"$($lan.Name)`"" -Wait -WindowStyle Hidden }
        Invoke-System ($T.log_private -f $lan.Name) {
            for ($i = 0; $i -lt 10; $i++) {
                $netProfile = Get-NetConnectionProfile -InterfaceIndex $idx -ErrorAction SilentlyContinue | Select-Object -First 1
                if (-not $netProfile) { Start-Sleep 3; continue }
                if ("$($netProfile.NetworkCategory)" -in 'Private', 'DomainAuthenticated') { break }
                try { Set-NetConnectionProfile -InterfaceIndex $idx -NetworkCategory Private -ErrorAction Stop; break } catch { Start-Sleep 3 }
            }
        }
        if (-not (Get-NetFirewallRule -DisplayName "$FirewallGroup - ping" -ErrorAction SilentlyContinue)) {
            Invoke-System $T.log_fw_ping {
                New-NetFirewallRule -DisplayName "$FirewallGroup - ping" -Group $FirewallGroup -Direction Inbound -Protocol ICMPv4 -IcmpType 8 -Action Allow -Profile Private, Domain | Out-Null
            }
        }
        # The port the PCs of the LAN take shared games from, open to the LAN's own network only. Nothing listens
        # on it unless the player ticks "Share" in the window; the cleaning removes it with the group.
        if (-not (Get-NetFirewallRule -DisplayName "$FirewallGroup - partage" -ErrorAction SilentlyContinue)) {
            Invoke-System ($T.log_fw_share -f $SharePort) {
                New-NetFirewallRule -DisplayName "$FirewallGroup - partage" -Group $FirewallGroup -Direction Inbound -Protocol TCP -LocalPort $SharePort -RemoteAddress LocalSubnet -Action Allow -Profile Private, Domain | Out-Null
            }
        }
        # A Block rule on PowerShell would still keep the other PCs out: off for the LAN, back on at the cleaning
        $blocking = @(Get-PowerShellBlocks)
        if ($blocking.Count) {
            Invoke-System ($T.log_fw_unblock_ps -f $blocking.Count) {
                Disable-NetFirewallRule -Name $blocking
                Add-ToState 'DisabledBlockRules' $blocking
            }
        }
        # Now, and not only with the games' firewall rules: installing them takes long, and a closed window or a
        # restart must not leave the virtual cards to come back
        if (@($Request.disable | Where-Object { $_ -and $_ -ne $lan.Name }).Count) { Install-GamesWatch @() -Cards }
    }

    # Lets the launcher and the installed games in. Reads the existing rules in two global reads
    # (rule by rule takes minutes), adds the missing ones, removes those of programs that are gone.
    function Update-Firewall([string[]]$Programs) {
        $wanted = New-Object 'Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
        foreach ($program in $Programs) { if ($program) { [void]$wanted.Add($program) } }
        $programOf = @{}
        foreach ($filter in @(Get-NetFirewallApplicationFilter -ErrorAction SilentlyContinue)) {
            if ($filter.Program -and $filter.Program -ne 'Any') { $programOf[$filter.InstanceID] = $filter.Program }
        }
        $have = New-Object 'Collections.Generic.HashSet[string]' ([StringComparer]::OrdinalIgnoreCase)
        $obsolete = @()
        foreach ($rule in @(Get-NetFirewallRule -Group $FirewallGroup -ErrorAction SilentlyContinue)) {
            $program = $programOf[$rule.Name]
            if (-not $program) { continue }   # the ping rule
            if ($wanted.Contains($program) -and $have.Add($program)) { continue }
            $obsolete += $rule
        }
        if ($obsolete.Count) { Invoke-System ($T.log_fw_obsolete -f $obsolete.Count) { $obsolete | Remove-NetFirewallRule -ErrorAction SilentlyContinue } }
        foreach ($program in $wanted) {
            if ($have.Contains($program)) { continue }
            Invoke-System ($T.log_fw_allow -f $program) {
                $name = "$FirewallGroup - " + (Split-Path (Split-Path $program -Parent) -Leaf) + '\' + (Split-Path $program -Leaf)
                New-NetFirewallRule -DisplayName $name -Group $FirewallGroup -Direction Inbound -Program $program -Action Allow -Profile Private, Domain | Out-Null
            }
        }
        # A "Block" rule (made when someone once clicked Cancel on the firewall prompt) wins over an Allow one
        $blocking = @(Get-NetFirewallRule -Direction Inbound -Action Block -Enabled True -ErrorAction SilentlyContinue |
                      Where-Object { $programOf[$_.Name] -and $wanted.Contains($programOf[$_.Name]) })
        if ($blocking.Count) {
            Invoke-System ($T.log_fw_unblock -f $blocking.Count) {
                $blocking | Disable-NetFirewallRule
                Add-ToState 'DisabledBlockRules' @($blocking | ForEach-Object Name)
            }
        }
        $script:Allowed = @($wanted)
    }

    # A game installed later from the launcher would make Windows ask at its first start. A scheduled task,
    # run by the system every minute, gives each new program of the games folders its rule: the firewall
    # knows programs, not folders. The cleaning after the LAN removes it.
    function Install-GamesWatch([string[]]$Folders, [switch]$Cards) {
        $folders = @($Folders | Where-Object { $_ })
        if (-not $folders.Count -and -not $Cards) { return }
        $what = if ($folders.Count) { $T.log_watch_on -f ($folders -join ', ') } else { $T.log_watch_cards }
        Invoke-System $what {
            Protect-StateDir
            $watchFile = Join-Path $stateDir 'firewall-watch.ps1'
            Remove-Item -Path (Join-Path $stateDir 'firewall-*') -Force -ErrorAction SilentlyContinue   # never a file someone else put there
            Set-Content -LiteralPath $watchFile -Value $WatchScript -Encoding UTF8
            @{ folders = $folders } | ConvertTo-Json | Set-Content -LiteralPath (Join-Path $stateDir 'firewall-watch.json') -Encoding UTF8
            # the programs just let through are known to it: it only adds the ones that come later
            [IO.File]::WriteAllLines((Join-Path $stateDir 'firewall-known.txt'), [string[]]@($script:Allowed | Where-Object { $_ } | ForEach-Object { "P|$_" }))
            $action = New-ScheduledTaskAction -Execute 'powershell.exe' -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$watchFile`""
            $triggers = @((New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval (New-TimeSpan -Minutes 1)), (New-ScheduledTaskTrigger -AtStartup))
            $principal = New-ScheduledTaskPrincipal -UserId 'S-1-5-18' -RunLevel Highest
            $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 5)
            Register-ScheduledTask -TaskName $WatchTask -Action $action -Trigger $triggers -Principal $principal -Settings $settings -Force | Out-Null
        }
    }

    function Undo-LanNetwork {
        $state = Read-State
        if (-not $state) { $script:Log.Add($T.log_nothing); return }
        $idx = [int]$state.Index
        $lan = Get-NetAdapter -InterfaceIndex $idx -ErrorAction SilentlyContinue
        if (-not $lan) { $lan = Get-NetAdapter -Name $state.Adapter -ErrorAction SilentlyContinue; if ($lan) { $idx = $lan.ifIndex } }
        if ($lan -and $state.Dhcp -ne 'Enabled' -and @($state.Addresses).Count) {
            Invoke-System ($T.log_static_back -f $state.Adapter) {
                Set-NetIPInterface -InterfaceIndex $idx -AddressFamily IPv4 -Dhcp Disabled
                Get-NetIPAddress -InterfaceIndex $idx -AddressFamily IPv4 -ErrorAction SilentlyContinue | Remove-NetIPAddress -Confirm:$false -ErrorAction SilentlyContinue
                $first = $true
                foreach ($address in $state.Addresses) {
                    $settings = @{ InterfaceIndex = $idx; IPAddress = $address.IP; PrefixLength = [int]$address.Prefix; AddressFamily = 'IPv4' }
                    if ($first -and @($state.Gateway).Count) { $settings.DefaultGateway = @($state.Gateway)[0] }
                    New-NetIPAddress @settings | Out-Null; $first = $false
                }
            }
        }
        if ($lan -and $state.AutomaticMetric) {   # absent from a state saved by an older Pilote
            Invoke-System ($T.log_metric_back -f $state.Adapter) {
                if ($state.AutomaticMetric -eq 'Enabled') { Set-NetIPInterface -InterfaceIndex $idx -AddressFamily IPv4 -AutomaticMetric Enabled }
                else { Set-NetIPInterface -InterfaceIndex $idx -AddressFamily IPv4 -InterfaceMetric ([int]$state.Metric) }
            }
        }
        $dns = @($state.StaticDns | Where-Object { $_ })
        if ($lan -and $dns.Count) { Invoke-System ($T.log_dns_back -f ($dns -join ', ')) { Set-DnsClientServerAddress -InterfaceIndex $idx -ServerAddresses $dns } }
        if ($lan -and $state.Category -eq 'Public') {
            Invoke-System ($T.log_public_back -f $state.Adapter) { Set-NetConnectionProfile -InterfaceIndex $idx -NetworkCategory Public -ErrorAction SilentlyContinue }
        }
        if ($state.Guid) {
            $key = "$netbt\Interfaces\Tcpip_$($state.Guid)"
            $value = if ($null -ne $state.NetbiosOptions) { [int]$state.NetbiosOptions } else { 0 }
            Invoke-System ($T.log_netbios_back -f $value, $state.Adapter) { if (Test-Path $key) { Set-ItemProperty -Path $key -Name NetbiosOptions -Value $value -Type DWord } }
        }
        if ($null -ne $state.EnableLMHOSTS) {
            Invoke-System ($T.log_lmhosts_back -f $state.EnableLMHOSTS) { Set-ItemProperty -Path $netbt -Name EnableLMHOSTS -Value ([int]$state.EnableLMHOSTS) -Type DWord }
        }
        if ($Simulation -or (Get-ScheduledTask -TaskName $WatchTask -ErrorAction SilentlyContinue)) {
            Invoke-System $T.log_watch_off { Stop-ScheduledTask -TaskName $WatchTask -ErrorAction SilentlyContinue; Unregister-ScheduledTask -TaskName $WatchTask -Confirm:$false }
        }
        foreach ($name in @($state.DisabledAdapters)) {
            if ($name) { Invoke-System ($T.log_adapter_on -f $name) { Enable-NetAdapter -Name $name -Confirm:$false -ErrorAction SilentlyContinue } }
        }
        Invoke-System ($T.log_fw_removed -f $FirewallGroup) { Get-NetFirewallRule -Group $FirewallGroup -ErrorAction SilentlyContinue | Remove-NetFirewallRule }
        foreach ($name in @($state.DisabledBlockRules)) {
            if ($name) { Invoke-System ($T.log_fw_block_back -f $name) { Enable-NetFirewallRule -Name $name -ErrorAction SilentlyContinue } }
        }
        Invoke-System $T.log_state_removed {
            Remove-Item -LiteralPath $stateFile -Force
            Remove-Item -Path (Join-Path $stateDir 'firewall-*') -Force -ErrorAction SilentlyContinue
            # its folder goes with it, once empty: nothing of this script stays on the PC
            if (-not (Get-ChildItem -LiteralPath $stateDir -Force | Select-Object -First 1)) { Remove-Item -LiteralPath $stateDir -Force -ErrorAction SilentlyContinue }
        }
    }

    function Invoke-Request($Request) {
        $script:Log.Clear()
        $result = @{ ok = $true; error = $null; log = @() }
        try {
            switch ($Request.task) {
                'network' { Set-LanNetwork $Request }
                'firewall' { Update-Firewall @($Request.programs); Install-GamesWatch @($Request.folders) }
                'undo' { Undo-LanNetwork }
                default { throw "unknown task: $($Request.task)" }
            }
        } catch { $result.ok = $false; $result.error = $_.Exception.Message }
        $result.log = @($script:Log)
        $result
    }
    function Write-Result([string]$Name, $Result) {
        $target = Join-Path $NetworkDir $Name
        $Result | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath "$target.tmp" -Encoding UTF8
        Move-Item -LiteralPath "$target.tmp" -Destination $target -Force   # the reader never sees half a file
    }

    if ($NetworkTask -eq 'Undo') { Write-Result 'result-undo.json' (Invoke-Request @{ task = 'undo' }); exit }
    $n = 0
    while ($true) {
        if ($ParentPid -and -not (Get-Process -Id $ParentPid -ErrorAction SilentlyContinue)) { break }   # the window is gone
        $file = Join-Path $NetworkDir "request-$($n + 1).json"
        if (-not (Test-Path -LiteralPath $file)) { Start-Sleep -Milliseconds 250; continue }
        $n++
        $request = Get-Content -LiteralPath $file -Raw -Encoding UTF8 | ConvertFrom-Json
        if ($request.task -eq 'exit') { break }
        Write-Result "result-$n.json" (Invoke-Request $request)
    }
    exit
}

# ------------------------------------------------------------------ alanbix-pilote:// links
# A button of the player's "My games" page opens Alanbix Pilote with one of these two links, and nothing else:
# install one game of the LAN, or free up space. Whatever the link asks, the window shows it and the player
# says yes first. Windows starts the fixed copy of this script for them (see Register-PiloteLink).
$LinkPattern = '^alanbix-pilote://(?:install/([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})|(free-space))/?$'
function ConvertTo-Request([string]$Link) {
    if ("$Link".Trim() -notmatch $LinkPattern) { return $null }
    if ($Matches[1]) { @{ Kind = 'install'; Ids = @($Matches[1].ToLower()) } } else { @{ Kind = 'free-space' } }
}
$LauncherDir = if ($InstallRoot) { $InstallRoot } else { Join-Path $env:LOCALAPPDATA 'LANCommander\LANCommander.Launcher' }
# Beside the launcher: the fixed copy of this script the links start, and the games the player removed
$PiloteHome = Join-Path (Split-Path $LauncherDir) 'AlanbixPilote'
$FromLink = Test-Path Env:ALANBIX_PILOTE_LINK
$Request = $null
if ($FromLink) {
    $Request = ConvertTo-Request $env:ALANBIX_PILOTE_LINK
    $LinkText = "$env:ALANBIX_PILOTE_LINK"; Remove-Item Env:ALANBIX_PILOTE_LINK   # the programs started from here have no use for it
    if (-not $Request) { exit }   # a link that is not one of the two: nothing at all
}
# One window at a time. Opened again (a second link, the file run twice), the open one gets the request and comes to the front.
$Single = New-Object Threading.Mutex($false, 'Local\AlanbixPilote')
$first = $false
try { $first = $Single.WaitOne(0) } catch [Threading.AbandonedMutexException] { $first = $true }
if (-not $first) {
    try {
        New-Item -ItemType Directory -Force -Path $PiloteHome | Out-Null
        Set-Content -LiteralPath (Join-Path $PiloteHome 'request.txt') -Value $(if ($Request) { $LinkText } else { 'show' }) -Encoding ASCII
    } catch {}
    exit
}

Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase, System.Windows.Forms
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
# The relay that lets the PCs of the LAN share game archives (relay.cs, put here by Alanbix when it hands this file out)
#__RELAY__#
Add-Type -TypeDefinition $RelaySource -ReferencedAssemblies System.Web.Extensions, System.Core

# ------------------------------------------------------------------ what the work shares with the window
# The launcher keeps its settings and session in a "Data" folder under the folder it is started from,
# and under %LOCALAPPDATA%\LANCommander\LANCommander.Launcher when that folder cannot be written to:
# the case of a lancommander:// link opened from a browser. Installed right there, both are one folder,
# so a link from Alanbix finds the launcher signed in instead of asking for the server again ($LauncherDir, above).
$S = [hashtable]::Synchronized(@{
    AlanbixUrl = $AlanbixUrl.TrimEnd('/'); Code = $Code; T = $T
    LauncherDir = $LauncherDir; GamesDir = $GamesDir; ZipsDir = $ZipsDir; NoShortcut = [bool]$NoShortcut
    Steps = [hashtable]::Synchronized(@{}); Progress = -1; Finished = $null; Ask = $null; ReportToken = $null; Setup = $null
    CodeSpent = $false   # the code of the file was refused: it is not sent again
    Approval = $null     # @{ Url; Word } while the player is asked to agree on their page
    PageFile = $PageFile
    ScriptFile = $(if ($env:ALANBIX_PILOTE_FILE) { $env:ALANBIX_PILOTE_FILE } else { $ScriptFile }); MainPid = $PID
    Simulation = [bool]$Simulation; NetworkServer = $NetworkServer; NetworkAnswer = $NetworkAnswer; NetworkPreset = $NetworkAnswer
    NetworkPlan = $null; NetworkDir = $null; NetworkRequests = 0; NetworkLog = @()
    NetworkKeep = @("$NetworkKeep" -split '\|' | Where-Object { $_ }); NetworkDisable = $null
    # Where the network part keeps the state before the LAN (the window only looks whether it is there).
    # A simulation keeps its own in the folder of its network part, known once that part has started.
    StateFile = $(if ($Simulation) { Join-Path $env:TEMP 'AlanbixPilote-simulation\network-state.json' } else { Join-Path $env:ProgramData 'AlanbixPilote\network-state.json' })
    InstalledGames = @(); Clean = $null; CleanState = ''; CleanResult = $null
    PiloteHome = $PiloteHome
    Request = $null           # what a link (or a button of this window) asks: @{ Kind = 'install'; Ids } or @{ Kind = 'free-space' }
    Confirm = $null; ConfirmAnswer = $null   # what the player is asked about that request, and their answer
    Offered = @()             # games of their tournaments the player removed: offered, not installed again
    Share = $false            # "Share my games with the LAN": ticked unless the player unticked it on this PC (see $ShareMark)
    RelaySet = $false         # the relay knows the player's session: sharing may start
})

# ------------------------------------------------------------------ the work (runs beside the window)
$Work = {
    param($S)
    $ErrorActionPreference = 'Stop'
    $exe = Join-Path $S.LauncherDir 'LANCommander.Launcher.exe'
    $settings = Join-Path $S.LauncherDir 'Data\Settings.yml'

    function Set-Step([string]$Name, [string]$State, [string]$Detail) { $S.Steps[$Name] = @{ State = $State; Detail = $Detail } }
    # What lets this PC come back without a code, next to the launcher that already holds the player's session
    $linkFile = Join-Path (Split-Path $S.LauncherDir) 'alanbix-pilote.json'
    function Read-Link {
        try {
            $saved = Get-Content -LiteralPath $linkFile -Raw -Encoding UTF8 | ConvertFrom-Json
            if ("$($saved.url)" -eq $S.AlanbixUrl -and $saved.link) { "$($saved.link)" }
        } catch {}
    }
    function Get-HttpStatus($Failure) { $status = 0; try { $status = [int]$Failure.Exception.Response.StatusCode } catch {}; $status }
    # The player's session, with whatever this PC holds: the code of the downloaded file (once, for ten minutes),
    # else what an earlier run left here, else the player's agreement on their own page. Nothing is typed.
    function Get-Setup {
        $base = "$($S.AlanbixUrl)/lancommander"
        # A run for a link's request leaves the steps of the last full run on the player's page
        $purpose = if ($S.Request) { 'request' } else { 'run' }
        if (-not $S.CodeSpent -and $S.Code) {   # the fixed copy the links start holds none
            try { return (Send-Json "$base/setup" @{ code = $S.Code; purpose = $purpose }) }
            catch { if ((Get-HttpStatus $_) -notin 404, 429) { throw }; $S.CodeSpent = $true }   # 429: too many wrong codes from this address, not this PC's doing
        }
        $link = Read-Link
        if ($link) {
            try { return (Send-Json "$base/setup" @{ link = $link; purpose = $purpose }) }
            catch { if ((Get-HttpStatus $_) -ne 404) { throw }; Remove-Item -LiteralPath $linkFile -Force -ErrorAction SilentlyContinue }
        }
        $asked = Send-Json "$base/approval" @{}
        $S.Approval = @{ Url = "$($S.AlanbixUrl)/dashboard/games?pilote=$($asked.request)"; Word = "$($asked.word)" }
        Set-Step 'pair' 'running' ($S.T.pair_waiting -f $asked.word)
        if ($S.PageFile) { Set-Content -LiteralPath $S.PageFile -Value $S.Approval.Url -Encoding ASCII }
        else { try { Start-Process $S.Approval.Url } catch {} }
        $until = (Get-Date).AddSeconds([int]$asked.expires_in)
        while ((Get-Date) -lt $until) {
            Start-Sleep -Seconds 2
            $answer = Send-Json "$base/setup" @{ request = "$($asked.request)"; purpose = $purpose }
            if (-not $answer.pending) { return $answer }
        }
        throw 'expired'
    }
    function Send-Json([string]$Url, $Body) {
        $json = $Body | ConvertTo-Json -Compress
        Invoke-RestMethod -Uri $Url -Method Post -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($json)) -TimeoutSec 60
    }
    # Alanbix shows this on the player's page; a lost report never stops the work
    function Send-Progress([string]$Step, [string]$State, [string]$Detail) {
        if (-not $S.ReportToken) { return }
        try { Send-Json "$($S.AlanbixUrl)/lancommander/progress" @{ token = $S.ReportToken; step = $Step; state = $State; detail = $Detail } | Out-Null } catch {}
    }
    # Runs the launcher without its window and waits for it; $WhileRunning is called about once a second meanwhile
    function Invoke-Launcher([string[]]$Arguments, [scriptblock]$WhileRunning) {
        $log = Join-Path $env:TEMP ('AlanbixPilote-' + [guid]::NewGuid().ToString('N'))
        $process = Start-Process -FilePath $exe -ArgumentList $Arguments -WorkingDirectory $S.LauncherDir -WindowStyle Hidden `
            -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err" -PassThru
        while (-not $process.WaitForExit(1000)) { if ($WhileRunning) { try { & $WhileRunning } catch {} } }
        $text = ''
        foreach ($f in "$log.out", "$log.err") {
            if (Test-Path -LiteralPath $f) { $text += [IO.File]::ReadAllText($f); Remove-Item -LiteralPath $f -Force -ErrorAction SilentlyContinue }
        }
        $text
    }
    function Get-GamesDirs {
        if (-not (Test-Path -LiteralPath $settings)) { return @() }
        $m = [regex]::Match([IO.File]::ReadAllText($settings), '(?m)^\s*InstallDirectories:\s*\r?\n((?:[ \t]*-[ \t]*.+\r?\n?)+)')
        if (-not $m.Success) { return @() }
        @($m.Groups[1].Value -split "`n" | ForEach-Object { ($_ -replace '^\s*-\s*', '').Trim().Trim("'", '"').Replace("''", "'") } | Where-Object { $_ })
    }
    function Test-GameInstalled([string]$GameId) {
        foreach ($dir in Get-GamesDirs) {
            if (-not (Test-Path -LiteralPath $dir)) { continue }
            foreach ($game in Get-ChildItem -LiteralPath $dir -Directory -ErrorAction SilentlyContinue) {
                if (Test-Path -LiteralPath (Join-Path $game.FullName ".lancommander\$GameId")) { return $true }
            }
        }
        $false
    }
    # ---- how far an install is. The launcher does not say while it works, but it writes the game straight
    # into its folder: the room lost on that disk, against the size the server gives, is a fair estimate
    # (other programs writing on the same disk at that moment blur it).
    function Get-GameSize($Setup, [string]$GameId) {
        try {
            $game = Invoke-RestMethod -Uri "$($Setup.server_url)/api/Games/$GameId" -Headers @{ Authorization = "Bearer $($Setup.token.access_token)" } -TimeoutSec 15
            [long](@($game.archives) | Sort-Object createdOn -Descending | Select-Object -First 1).uncompressedSize
        } catch { 0 }
    }
    function Get-GamesDrive {
        try { New-Object IO.DriveInfo ([IO.Path]::GetPathRoot(@(Get-GamesDirs)[0])) } catch { $null }   # none for a network folder
    }
    # ---- game sharing between the PCs of the LAN (relay.cs). The copies kept for the others live on the games
    # disk, in a folder of the games folder that the launcher does not know (it carries no .lancommander mark).
    function Get-CopiesDir { $dir = @(Get-GamesDirs)[0]; if ($dir) { Join-Path $dir '.alanbix-partage' } }
    function Set-Relay($Setup) {
        [AlanbixPilote.Relay]::Setup("$($Setup.server_url)", $S.AlanbixUrl, "$($Setup.report_token)", (Get-CopiesDir))
        [AlanbixPilote.Relay]::Allowed = $Setup.sharing -ne $false
        $S.RelaySet = $true
    }
    # The launcher's server address: the relay on this PC while it installs, then the LAN's server again
    function Set-ServerAddress([string]$Address) {
        $text = [IO.File]::ReadAllText($settings)
        $text = [regex]::Replace($text, '(?m)^(  ServerAddress:)[^

]*', "`$1 $Address/")
        [IO.File]::WriteAllText($settings, $text, (New-Object Text.UTF8Encoding $false))
    }
    # A zip of this game the player already has (taken before the LAN): the relay installs from it. Only the very
    # archive of the server is used: same size, then same SHA-256, which Alanbix computes the first time it is asked.
    function Use-LocalZip($Game, [string]$Checking) {
        if (-not $S.ZipsDir -or -not (Test-Path -LiteralPath $S.ZipsDir)) { return }
        $ask = { Send-Json "$($S.AlanbixUrl)/lancommander/share/reference" @{ token = $S.ReportToken; game = "$($Game.id)" } }
        $ref = & $ask
        $zips = @(Get-ChildItem -LiteralPath $S.ZipsDir -Filter *.zip -File -Recurse -Depth 2 -ErrorAction SilentlyContinue |
                  Where-Object { $_.Length -eq $ref.size -and -not (Test-Path -LiteralPath "$($_.FullName).aria2") })   # not still downloading
        if (-not $zips.Count) { return }
        Set-Step 'games' 'running' $Checking
        $until = (Get-Date).AddMinutes(10)
        while (-not $ref.sha256 -and (Get-Date) -lt $until) { Start-Sleep -Seconds 3; $ref = & $ask }
        if (-not $ref.sha256) { return }
        foreach ($zip in $zips) {
            if ((Get-FileHash -LiteralPath $zip.FullName -Algorithm SHA256).Hash -eq $ref.sha256) {
                [AlanbixPilote.Relay]::UseFile("$($Game.id)", $zip.FullName, "$($ref.sha256)", [long]$ref.installed)
                return
            }
        }
    }

    # ---- network: what would change (read without rights), then the part that runs as administrator
    function Get-NetworkPlan([string]$ServerUrl) {
        $address = $S.NetworkServer
        if (-not $address) {
            $ip = [Net.Dns]::GetHostAddresses(([Uri]$ServerUrl).Host) | Where-Object { $_.AddressFamily -eq 'InterNetwork' } | Select-Object -First 1
            if (-not $ip -or [Net.IPAddress]::IsLoopback($ip)) { return @{ Skip = $true; Reason = $S.T.net_local } }
            $address = $ip.ToString()
        }
        if (-not $S.ScriptFile) { return @{ Skip = $true; Reason = $S.T.net_no_file } }
        $route = Find-NetRoute -RemoteIPAddress $address | Where-Object { $_.InterfaceIndex } | Select-Object -First 1
        $lan = Get-NetAdapter -InterfaceIndex $route.InterfaceIndex
        if ($lan.InterfaceDescription -match 'WireGuard|Tunnel|TAP|VPN|ZeroTier|Wintun|OpenVPN|Tailscale') { return @{ Skip = $true; Reason = $S.T.net_vpn } }
        $keep = @($lan.ifIndex)
        if ($lan.InterfaceDescription -match 'Hyper-V') {
            # the physical card that carries a Hyper-V virtual one stays on with it
            try {
                $keep += @(Get-NetAdapterBinding -ComponentID vms_pp -ErrorAction Stop | Where-Object Enabled |
                           ForEach-Object { (Get-NetAdapter -Name $_.Name -ErrorAction SilentlyContinue).ifIndex })
            } catch {}
        }
        $others = @(Get-NetAdapter | Where-Object {
            $_.ifIndex -notin $keep -and $_.Status -ne 'Disabled' -and "$($_.Name) $($_.InterfaceDescription)" -notmatch 'Xbox|Bluetooth|Loopback'
        })
        $static = ''
        if ((Get-NetIPInterface -InterfaceIndex $lan.ifIndex -AddressFamily IPv4).Dhcp -ne 'Enabled') {
            $static = (Get-NetIPAddress -InterfaceIndex $lan.ifIndex -AddressFamily IPv4 -ErrorAction SilentlyContinue | ForEach-Object IPAddress) -join ', '
        }
        @{ Skip = $false; LanIndex = $lan.ifIndex; LanName = "$($lan.Name) ($($lan.InterfaceDescription))"; Static = $static
           Others = @($others | ForEach-Object { @{ Name = $_.Name; Label = "$($_.Name) ($($_.InterfaceDescription))"
                                                   Virtual = "$($_.InterfaceDescription)" -match 'Hyper-V|VirtualBox|VMware|Hamachi|Radmin|ZeroTier|Tailscale|WireGuard|Wintun|OpenVPN|TAP-|VPN|Tunnel' } }) }
    }
    function Start-NetworkPart {
        $S.NetworkDir = Join-Path $env:TEMP ('AlanbixPilote-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Force -Path $S.NetworkDir | Out-Null
        if ($S.Simulation) { $S.StateFile = Join-Path $S.NetworkDir 'network-state.json' }
        $quote = { param($text) "'" + $text.Replace("'", "''") + "'" }
        $command = "& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 -LiteralPath $(& $quote $S.ScriptFile)))) " +
                   "-NetworkTask Serve -NetworkDir $(& $quote $S.NetworkDir) -ParentPid $($S.MainPid)" + $(if ($S.Simulation) { ' -Simulation' })
        $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-Command', "`"$command`"")
        try {
            # A simulation changes nothing, so it asks for no rights
            if ($S.Simulation) { Start-Process powershell -ArgumentList $arguments -WindowStyle Hidden }
            else { Start-Process powershell -Verb RunAs -ArgumentList $arguments }
            $true
        } catch { $false }
    }
    function Send-NetworkRequest($Request, [int]$TimeoutSeconds = 240) {
        $S.NetworkRequests++
        $n = $S.NetworkRequests
        $file = Join-Path $S.NetworkDir "request-$n.json"
        $Request | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath "$file.tmp" -Encoding UTF8
        Move-Item -LiteralPath "$file.tmp" -Destination $file -Force
        if ($Request.task -eq 'exit') { return }
        $answer = Join-Path $S.NetworkDir "result-$n.json"
        for ($i = 0; $i -lt $TimeoutSeconds * 4; $i++) {
            if (Test-Path -LiteralPath $answer) { return (Get-Content -LiteralPath $answer -Raw -Encoding UTF8 | ConvertFrom-Json) }
            Start-Sleep -Milliseconds 250
        }
        throw 'the network part did not answer'
    }
    # The launcher and every program of the installed games: the firewall lets them in
    function Get-GamePrograms {
        $junk = '^(unins|crash|unitycrashhandler|vc_?redist|dxsetup|dxwebsetup|directx|dotnet|setup|uninstall|ue4prereq|ueprereq|easyanticheat|be_|battleye|cefprocess|.*webhelper|.*crashreport)'
        $programs = @($exe)
        foreach ($dir in Get-GamesDirs) {
            if (-not (Test-Path -LiteralPath $dir)) { continue }
            foreach ($game in Get-ChildItem -LiteralPath $dir -Directory -ErrorAction SilentlyContinue) {
                if (-not (Test-Path -LiteralPath (Join-Path $game.FullName '.lancommander'))) { continue }
                $programs += @(Get-ChildItem -LiteralPath $game.FullName -Recurse -File -Filter *.exe -ErrorAction SilentlyContinue |
                               Where-Object { $_.BaseName -notmatch $junk -and $_.FullName -notlike "$($game.FullName)\.lancommander\*" } | ForEach-Object FullName)
            }
        }
        @($programs | Where-Object { $_ -and (Test-Path -LiteralPath $_) } | Select-Object -Unique)
    }

    # The address the launcher keeps: the organiser's frontal when there is one (the launcher's own game downloads
    # may then come from a PC of the LAN), else the server. This script itself always talks to the server.
    function Get-LauncherAddress($Setup) { $(if ($Setup.launcher_url) { "$($Setup.launcher_url)" } else { "$($Setup.server_url)" }).TrimEnd('/') }

    # Signs the launcher in: the session goes into its settings, so the player types no password
    function Set-LauncherSession($Setup) {
        $expires = ([datetime]::Parse("$($Setup.token.expiration)", [Globalization.CultureInfo]::InvariantCulture,
            [Globalization.DateTimeStyles]'AdjustToUniversal, AssumeUniversal')).ToString('yyyy-MM-ddTHH:mm:ss.fffffffZ')
        $auth = @('Authentication:', "  ServerAddress: $(Get-LauncherAddress $Setup)/", '  Token:',
                  "    AccessToken: $($Setup.token.access_token)", "    RefreshToken: $($Setup.token.refresh_token)", "    Expiration: $expires")
        $lines = New-Object Collections.Generic.List[string]
        if (Test-Path -LiteralPath $settings) {
            $old = [IO.File]::ReadAllLines($settings); $found = $false; $i = 0
            while ($i -lt $old.Count) {
                if ($old[$i] -match '^Authentication:\s*$') {
                    $found = $true; $lines.AddRange([string[]]$auth); $i++
                    while ($i -lt $old.Count -and $old[$i] -notmatch '^\S') {
                        # the block's other settings stay; its address and session are the new ones
                        if ($old[$i] -match '^  (?!ServerAddress:|Token:)\S') { $lines.Add($old[$i]) }
                        $i++
                    }
                } else { $lines.Add($old[$i]); $i++ }
            }
            if (-not $found) { $lines.InsertRange(0, [string[]]$auth) }
        } else { $lines.AddRange([string[]]$auth) }
        if ($S.GamesDir) {
            # The folder the player just chose becomes the launcher's games folder
            $folder = "  - '$($S.GamesDir.Replace("'", "''"))'"
            $at = -1
            for ($i = 0; $i -lt $lines.Count; $i++) { if ($lines[$i] -match '^\s+InstallDirectories:') { $at = $i; break } }
            if ($at -ge 0) {
                while ($at + 1 -lt $lines.Count -and $lines[$at + 1] -match '^\s*-\s') { $lines.RemoveAt($at + 1) }
                $lines[$at] = '  InstallDirectories:'
                $lines.Insert($at + 1, $folder)
            } else {
                $games = $lines.IndexOf('Games:')
                if ($games -ge 0) { $lines.InsertRange($games + 1, [string[]]@('  InstallDirectories:', $folder)) }
                else { $lines.AddRange([string[]]@('Games:', '  InstallDirectories:', $folder)) }
            }
        }
        New-Item -ItemType Directory -Force -Path (Split-Path $settings) | Out-Null
        [IO.File]::WriteAllLines($settings, $lines, (New-Object Text.UTF8Encoding $false))
    }

    # ---- after the LAN: the boxes the player ticked in the cleaning panel. Only what the launcher and this
    # script put on the PC goes: the launcher's own folder, and the game folders that carry its mark.
    function Get-LauncherGames {
        foreach ($dir in Get-GamesDirs) {
            if (-not (Test-Path -LiteralPath $dir)) { continue }
            foreach ($game in Get-ChildItem -LiteralPath $dir -Directory -ErrorAction SilentlyContinue) {
                $mark = Join-Path $game.FullName '.lancommander'
                if (-not (Test-Path -LiteralPath $mark)) { continue }
                @{ Name = $game.Name; Path = $game.FullName; Root = $dir
                   Ids = @(Get-ChildItem -LiteralPath $mark -ErrorAction SilentlyContinue | ForEach-Object Name | Where-Object { $_ -match '^[0-9a-fA-F-]{36}$' }) }
            }
        }
    }
    function Remove-Folder([string]$Path) {
        try { Remove-Item -LiteralPath $Path -Recurse -Force -ErrorAction Stop }
        catch { Start-Process cmd -ArgumentList '/c', 'rd', '/s', '/q', "`"\\?\$Path`"" -Wait -WindowStyle Hidden }   # paths too long for the first way
        -not (Test-Path -LiteralPath $Path)
    }
    # ---- what Alanbix Pilote remembers on this PC: the games the launcher had at its last run, and the ones the
    # player removed since (in "Free up space", or in the launcher). A removed game is not installed again by
    # itself: the window offers it.
    $stateFile = Join-Path $S.PiloteHome 'state.json'
    function Read-PiloteState {
        $state = @{ installed = @(); removed = @(); zips = '' }
        try {
            $saved = Get-Content -LiteralPath $stateFile -Raw -Encoding UTF8 | ConvertFrom-Json
            $state.installed = @($saved.installed | Where-Object { $_ }); $state.removed = @($saved.removed | Where-Object { $_ })
            $state.zips = "$($saved.zips)"
        } catch {}
        $state
    }
    function Save-PiloteState($State) {
        try {
            New-Item -ItemType Directory -Force -Path $S.PiloteHome | Out-Null
            $zips = if ($S.ZipsDir) { "$($S.ZipsDir)" } else { "$($State.zips)" }
            @{ installed = @($State.installed | Select-Object -Unique); removed = @($State.removed | Select-Object -Unique); zips = $zips } |
                ConvertTo-Json | Set-Content -LiteralPath $stateFile -Encoding UTF8
        } catch {}   # only a game removed earlier might be offered as new
    }
    function Get-InstalledIds { @(Get-LauncherGames | ForEach-Object { $_.Ids } | ForEach-Object { "$_".ToLower() }) }
    function Save-Installed { $state = Read-PiloteState; $state.installed = Get-InstalledIds; Save-PiloteState $state }
    function Get-Size([long]$Bytes) {
        if ($Bytes -ge 1e9) { $S.T.size_gb -f [math]::Round($Bytes / 1e9, 1) } else { $S.T.size_mb -f [math]::Round($Bytes / 1e6) }
    }

    # ---- the alanbix-pilote:// links, for this user only (no administrator). Windows starts a fixed copy of this
    # script (the downloaded file may move or go), through a few lines that hand it the link as a plain text: the
    # link never reaches cmd.exe nor a parameter, it is only ever a text that must match $LinkPattern.
    $piloteKey = 'HKCU:\Software\Classes\alanbix-pilote'
    $LinkStarter = @'
# Windows starts this for an alanbix-pilote:// link: Alanbix Pilote, beside it, gets the link as a plain text
$env:ALANBIX_PILOTE_LINK = $(if ("$args") { "$args" } else { '-' })
$env:ALANBIX_PILOTE_FILE = Join-Path $PSScriptRoot 'Alanbix-Pilote.cmd'
& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 -LiteralPath $env:ALANBIX_PILOTE_FILE)))
'@
    function Register-PiloteLink {
        New-Item -ItemType Directory -Force -Path $S.PiloteHome | Out-Null
        $copy = Join-Path $S.PiloteHome 'Alanbix-Pilote.cmd'
        $utf8 = New-Object Text.UTF8Encoding $false   # cmd.exe reads the first lines: no byte order mark
        if ([IO.Path]::GetFullPath($S.ScriptFile) -ne [IO.Path]::GetFullPath($copy)) {
            # without the one-time code of the download: it is spent, and the copy is started again and again
            $text = [IO.File]::ReadAllText($S.ScriptFile) -replace '(?m)^\$Code = ''[^'']*''', '$$Code = '''''
            [IO.File]::WriteAllText($copy, $text, $utf8)
        }
        $starter = Join-Path $S.PiloteHome 'link.ps1'
        [IO.File]::WriteAllText($starter, $LinkStarter, $utf8)
        $powershell = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
        New-Item -Path "$piloteKey\shell\open\command" -Force | Out-Null
        Set-ItemProperty -LiteralPath $piloteKey -Name '(default)' -Value 'URL:Alanbix Pilote'
        Set-ItemProperty -LiteralPath $piloteKey -Name 'URL Protocol' -Value ''
        # the name the browser shows when it asks whether to open the link (without it: "Windows PowerShell")
        Set-ItemProperty -LiteralPath "$piloteKey\shell\open" -Name 'FriendlyAppName' -Value 'Alanbix Pilote'
        Set-ItemProperty -LiteralPath "$piloteKey\shell\open\command" -Name '(default)' `
            -Value "`"$powershell`" -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$starter`" `"%1`""
        # The player's "My games" page now offers buttons that open this window
        if ($S.ReportToken) { try { Send-Json "$($S.AlanbixUrl)/lancommander/pilote-link" @{ token = $S.ReportToken; declared = $true } | Out-Null } catch {} }
    }

    if ($S.Clean) {
        function Add-Line([string]$Text) { $S.NetworkLog = @($S.NetworkLog) + $Text }
        try {
            $installed = @(Get-LauncherGames)   # read first: the launcher's settings name the games folders
            if ($S.Clean.Network) {
                # One run of the administrator part, then its answer
                $S.CleanState = $S.T.undo_running
                $dir = if ($S.Simulation) { Split-Path $S.StateFile } else { Join-Path $env:TEMP ('AlanbixPilote-' + [guid]::NewGuid().ToString('N')) }
                New-Item -ItemType Directory -Force -Path $dir | Out-Null
                Remove-Item -LiteralPath (Join-Path $dir 'result-undo.json') -Force -ErrorAction SilentlyContinue
                $quote = { param($text) "'" + $text.Replace("'", "''") + "'" }
                $command = "& ([scriptblock]::Create((Get-Content -Raw -Encoding UTF8 -LiteralPath $(& $quote $S.ScriptFile)))) " +
                           "-NetworkTask Undo -NetworkDir $(& $quote $dir)" + $(if ($S.Simulation) { ' -Simulation' })
                $arguments = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-WindowStyle', 'Hidden', '-Command', "`"$command`"")
                if ($S.Simulation) { Start-Process powershell -ArgumentList $arguments -WindowStyle Hidden -Wait }
                else { Start-Process powershell -Verb RunAs -ArgumentList $arguments -Wait }
                $result = Get-Content -LiteralPath (Join-Path $dir 'result-undo.json') -Raw -Encoding UTF8 | ConvertFrom-Json
                foreach ($line in @($result.log)) { Add-Line $line }
                if (-not $result.ok) { throw $result.error }
                # The step no longer says "ready", in the window and on the player's page in Alanbix (when it can be told)
                Set-Step 'network' 'skipped' $S.T.undo_done; Send-Progress 'network' 'removed' ''
            }
            if ($S.Clean.Games -or $S.Clean.Launcher) {
                Get-Process 'LANCommander.Launcher' -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path -like "$($S.LauncherDir)*" } |
                    ForEach-Object { [void]$_.CloseMainWindow(); if (-not $_.WaitForExit(5000)) { $_.Kill() } }
                # The copies kept for the other PCs go first, and sharing stops
                $copies = Get-CopiesDir
                if ($copies -and (Test-Path -LiteralPath $copies)) {
                    [AlanbixPilote.Relay]::Setup("$($S.Setup.server_url)", $S.AlanbixUrl, "$($S.ReportToken)", $copies)
                    $S.Share = $false; [AlanbixPilote.Relay]::StopSharing()
                    $count = [AlanbixPilote.Relay]::DropAll('cleaning')
                    if (Test-Path -LiteralPath $copies) { [void](Remove-Folder $copies) }
                    Add-Line ($S.T.log_copies_removed -f $count)
                }
            }
            if ($S.Clean.Games) {
                # A launcher that reaches its server uninstalls for good: the server, and Alanbix, hear about it.
                # At home, away from the LAN, the folders are simply deleted.
                $online = $false
                if ((Test-Path -LiteralPath $exe) -and (Test-Path -LiteralPath $settings)) {
                    $address = [regex]::Match([IO.File]::ReadAllText($settings), '(?m)^\s*ServerAddress:\s*(\S+)').Groups[1].Value.Trim("'", '"')
                    try {
                        $server = [Uri]$address; $probe = New-Object Net.Sockets.TcpClient
                        try { $online = $probe.ConnectAsync($server.Host, $server.Port).Wait(1500) -and $probe.Connected } finally { $probe.Close() }
                    } catch {}
                }
                $gone = 0
                foreach ($game in $installed) {
                    $S.CleanState = $S.T.clean_running_game -f $game.Name
                    if ($online) { foreach ($id in $game.Ids) { [void](Invoke-Launcher @('Uninstall', '--GameId', $id)) } }
                    if (-not (Test-Path -LiteralPath $game.Path) -or (Remove-Folder $game.Path)) { $gone++; Add-Line ($S.T.log_game_removed -f $game.Name) }
                    else { Add-Line ($S.T.log_game_kept -f $game.Name) }
                }
                # A games folder left empty goes too; one that still holds something stays
                foreach ($root in @($installed | ForEach-Object { $_.Root } | Select-Object -Unique)) {
                    if ((Test-Path -LiteralPath $root) -and -not (Get-ChildItem -LiteralPath $root -Force | Select-Object -First 1)) {
                        Remove-Item -LiteralPath $root -Force -ErrorAction SilentlyContinue
                    }
                }
                Save-Installed   # deleted by the cleaning, not removed by the player: offered as new next time
                Set-Step 'games' 'skipped' ($S.T.clean_games_done -f $gone); Send-Progress 'games' 'removed' ''
            }
            if ($S.Clean.Launcher -and (Test-Path -LiteralPath $exe)) {
                $S.CleanState = $S.T.clean_running_launcher
                # The shortcut this script put on the Desktop, and the one the launcher adds to the Start menu
                # when it is opened: each goes only if it leads to this launcher
                $shell = New-Object -ComObject WScript.Shell
                foreach ($place in 'Desktop', 'Programs') {
                    $shortcutFile = Join-Path ([Environment]::GetFolderPath($place)) 'LANCommander.lnk'
                    if ((Test-Path -LiteralPath $shortcutFile) -and $shell.CreateShortcut($shortcutFile).TargetPath -eq $exe) {
                        Remove-Item -LiteralPath $shortcutFile -Force; Add-Line ($S.T."log_shortcut_removed_$place")
                    }
                }
                # The lancommander:// links, when the launcher registered them for this user and they lead to this launcher
                $link = 'HKCU:\Software\Classes\lancommander'
                $opens = "$((Get-ItemProperty -LiteralPath "$link\shell\open\command" -ErrorAction SilentlyContinue).'(default)')"
                if ($opens.IndexOf($exe, [StringComparison]::OrdinalIgnoreCase) -ge 0) { Remove-Item -LiteralPath $link -Recurse -Force; Add-Line $S.T.log_link_removed }
                # The session leaves with the launcher: this PC asks again next time, and Alanbix forgets it
                $link = Read-Link
                if ($link) { try { Send-Json "$($S.AlanbixUrl)/lancommander/unlink" @{ link = $link } | Out-Null } catch {} }
                Remove-Item -LiteralPath $linkFile -Force -ErrorAction SilentlyContinue
                # The alanbix-pilote:// links and the fixed copy they start, when they are this script's
                $opens = "$((Get-ItemProperty -LiteralPath "$piloteKey\shell\open\command" -ErrorAction SilentlyContinue).'(default)')"
                if ($opens.IndexOf($S.PiloteHome, [StringComparison]::OrdinalIgnoreCase) -ge 0) { Remove-Item -LiteralPath $piloteKey -Recurse -Force; Add-Line $S.T.log_pilote_link_removed }
                if ($S.ReportToken) { try { Send-Json "$($S.AlanbixUrl)/lancommander/pilote-link" @{ token = $S.ReportToken; declared = $false } | Out-Null } catch {} }
                if ((Test-Path -LiteralPath $S.PiloteHome) -and -not (Remove-Folder $S.PiloteHome)) { throw $S.PiloteHome }
                if (-not (Remove-Folder $S.LauncherDir)) { throw $S.LauncherDir }
                $parent = Split-Path $S.LauncherDir   # ...\LANCommander, once nothing else is left in it
                if ((Split-Path $parent -Leaf) -eq 'LANCommander' -and -not (Get-ChildItem -LiteralPath $parent -Force | Select-Object -First 1)) {
                    Remove-Item -LiteralPath $parent -Force -ErrorAction SilentlyContinue
                }
                Add-Line ($S.T.log_launcher_removed -f $S.LauncherDir)
                Set-Step 'launcher' 'skipped' $S.T.clean_launcher_done; Send-Progress 'launcher' 'removed' ''
            }
            $S.CleanResult = 'ok'
        } catch { $S.CleanResult = "$($_.Exception.Message)" }
        $S.InstalledGames = @(Get-LauncherGames | ForEach-Object { $_.Name })
        return
    }
    $S.InstalledGames = @(Get-LauncherGames | ForEach-Object { $_.Name })   # what the cleaning panel can offer, even if the rest fails

    # ---- 1. the code against the player's session
    $setup = $S.Setup   # "Try again" after a later step failed: the code is used up, its answer still holds
    if (-not $setup) {
        Set-Step 'pair' 'running' $S.T.pair_running
        try { $setup = Get-Setup }
        catch {
            $words = @{ 403 = $S.T.pair_refused; 404 = $S.T.pair_expired; 429 = $S.T.pair_too_many }
            $text = $words[(Get-HttpStatus $_)]
            if (-not $text) { $text = if ("$($_.Exception.Message)" -eq 'expired') { $S.T.pair_expired } else { $S.T.pair_failed_net -f $_.Exception.Message } }
            Set-Step 'pair' 'failed' $text
            $S.Approval = $null; $S.Finished = 'failed'; return
        }
        $S.Approval = $null
        $S.Setup = $setup
        if ($setup.link) {
            try {
                New-Item -ItemType Directory -Force -Path (Split-Path $linkFile) | Out-Null
                @{ url = $S.AlanbixUrl; link = "$($setup.link)" } | ConvertTo-Json | Set-Content -LiteralPath $linkFile -Encoding UTF8
            } catch {}   # this PC will only be asked again next time
        }
    }
    $S.ReportToken = $setup.report_token
    Set-Step 'pair' 'done' ($S.T.pair_done -f $setup.username)
    try { Set-Relay $setup } catch {}

    # ---- 2. the network, only with the player's agreement. Whatever happens here, the rest goes on.
    $networkOn = $false
    function Complete([string]$Result) {
        if ($networkOn) { try { Send-NetworkRequest @{ task = 'exit' } } catch {} }
        $S.InstalledGames = @(Get-LauncherGames | ForEach-Object { $_.Name })
        try { Save-Installed } catch {}
        # The room on the games disk, for the "My PC" bar of the player's page
        if ($S.RelaySet) { try { Set-Relay $setup; [AlanbixPilote.Relay]::SendState($null, $null) } catch {} }
        $S.Progress = -1; $S.Finished = $Result
    }
    # A game the launcher had at the last run and has no longer was removed by the player (in the launcher, or here)
    $lanGames = @{}
    foreach ($game in @($setup.lan_games)) { $lanGames["$($game.id)".ToLower()] = $game }
    $memory = Read-PiloteState
    if (-not $S.ZipsDir) { $S.ZipsDir = $memory.zips }
    if (Test-Path -LiteralPath $exe) {
        $now = Get-InstalledIds
        $memory.removed = @(@($memory.removed) + @($memory.installed | Where-Object { $_ -notin $now }))
        $memory.installed = $now
        Save-PiloteState $memory
    }

    # ---- what a link (or a button of this window) asks: the player says yes, or ticks, before anything is done
    $request = $S.Request
    if ($request) {
        Set-Step 'network' 'skipped' $S.T.req_kept
        if ($request.Kind -eq 'install') {
            $ids = @($request.Ids | Where-Object { $lanGames.ContainsKey($_) })   # only a game of the LAN
            if (-not $ids.Count) { Set-Step 'launcher' 'skipped' $S.T.req_kept; Set-Step 'games' 'failed' $S.T.req_unknown_game; Complete 'failed'; return }
            $request.Ids = $ids
            $S.Confirm = @{ Kind = 'install'; Names = @($ids | ForEach-Object { $lanGames[$_].name }) }
        } else {
            # The installed games, those whose tournaments are over for the player first, then those of no
            # tournament of theirs, then those they still play
            $mine = @($setup.games | ForEach-Object { "$($_.id)".ToLower() })
            # The copies kept for the other PCs of the LAN come before any game, ticked
            $copies = @([AlanbixPilote.Relay]::Games()).Count
            $list = @()
            if ($copies) {
                $bytes = [AlanbixPilote.Relay]::CopiesSize()
                $list += @{ Name = ''; Path = '::copies'; Ids = @(); Order = -1; Bytes = $bytes; Ticked = $true
                            Label = ($S.T.free_copies -f $copies, (Get-Size $bytes)) }
            }
            $list += foreach ($game in Get-LauncherGames) {
                $ids = @($game.Ids | ForEach-Object { "$_".ToLower() })
                $order = if (@($ids | Where-Object { $_ -in $mine }).Count) { 2 } elseif (@($ids | Where-Object { $lanGames[$_].finished }).Count) { 0 } else { 1 }
                $bytes = [long](Get-ChildItem -LiteralPath $game.Path -Recurse -File -Force -ErrorAction SilentlyContinue | Measure-Object Length -Sum).Sum
                @{ Name = $game.Name; Path = $game.Path; Ids = $ids; Order = $order; Bytes = $bytes
                   Label = (@($S.T.free_game_finished, $S.T.free_game_other, $S.T.free_game_mine)[$order] -f $game.Name, (Get-Size $bytes)) }
            }
            $drive = Get-GamesDrive
            $S.Confirm = @{ Kind = 'free-space'; Games = @($list | Sort-Object { $_.Order }, { -$_.Bytes })
                            Disk = $(if ($drive) { $S.T.free_disk -f $drive.Name, (Get-Size $drive.AvailableFreeSpace) } else { '' }) }
        }
        $S.ConfirmAnswer = $null
        if ($request.Confirmed) { $S.ConfirmAnswer = 'go' }   # a button of this window: the click was the yes
        else { $S.Ask = 'confirm'; while ($null -eq $S.ConfirmAnswer) { Start-Sleep -Milliseconds 200 } }
        if ($S.ConfirmAnswer -eq 'cancel') {
            foreach ($name in 'launcher', 'games') { Set-Step $name 'skipped' $S.T.req_cancelled }
            Complete 'cancelled'; return
        }
    }

    # ---- free up space: the launcher uninstalls each game the player ticked (Alanbix hears it from LANCommander)
    if ($request.Kind -eq 'free-space') {
        Set-Step 'launcher' 'skipped' $S.T.req_kept
        $gone = @(); $freed = 0
        Get-Process 'LANCommander.Launcher' -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path -like "$($S.LauncherDir)*" } |
            ForEach-Object { [void]$_.CloseMainWindow(); if (-not $_.WaitForExit(5000)) { $_.Kill() } }   # its library is about to change
        if ('::copies' -in @($S.ConfirmAnswer)) {
            $bytes = [AlanbixPilote.Relay]::CopiesSize()
            $S.Share = $false; [AlanbixPilote.Relay]::StopSharing()   # unticked in the window: nothing left to share
            [void][AlanbixPilote.Relay]::DropAll('freed'); $freed += $bytes
        }
        foreach ($game in @($S.Confirm.Games | Where-Object { $_.Path -ne '::copies' -and $_.Path -in @($S.ConfirmAnswer) })) {
            Set-Step 'games' 'running' ($S.T.free_running -f $game.Name)
            if (Test-Path -LiteralPath $exe) { foreach ($id in $game.Ids) { [void](Invoke-Launcher @('Uninstall', '--GameId', $id)) } }
            if (-not (Test-Path -LiteralPath $game.Path) -or (Remove-Folder $game.Path)) {
                $gone += $game.Name; $freed += $game.Bytes
                $memory.removed = @(@($memory.removed) + $game.Ids)
            } else { $S.NetworkLog = @($S.NetworkLog) + ($S.T.log_game_kept -f $game.Name) }
        }
        Save-PiloteState $memory
        Set-Step 'games' 'done' ($S.T.free_done -f $gone.Count, (Get-Size $freed))
        Complete 'ok'; return
    }

    try {
        Set-Step 'network' 'running' $S.T.net_checking
        # a request leaves the network as it is: the first run set it up
        $plan = if ($request) { @{ Skip = $true; Reason = $S.T.req_kept } } else { Get-NetworkPlan $setup.server_url }
        if ($request) { Set-Step 'network' 'skipped' $plan.Reason }
        elseif ($plan.Skip) { Set-Step 'network' 'skipped' $plan.Reason; Send-Progress 'network' 'skipped' '' }
        else {
            $S.NetworkPlan = $plan
            if (-not $S.NetworkPreset) { Set-Step 'network' 'running' $S.T.net_asking; $S.NetworkAnswer = $null; $S.Ask = 'network'; while (-not $S.NetworkAnswer) { Start-Sleep -Milliseconds 200 } }
            if ($S.NetworkAnswer -ne 'apply') { Set-Step 'network' 'skipped' $S.T.net_skipped; Send-Progress 'network' 'skipped' '' }
            else {
                Set-Step 'network' 'running' $S.T.net_applying; Send-Progress 'network' 'running' ''
                if (-not (Start-NetworkPart)) { Set-Step 'network' 'skipped' $S.T.net_refused; Send-Progress 'network' 'skipped' '' }
                else {
                    $networkOn = $true
                    # The cards the player left ticked in the window; all of them when nothing was asked (tests)
                    $disable = if ($null -ne $S.NetworkDisable) { @($S.NetworkDisable) } else { @($plan.Others | ForEach-Object { $_.Name } | Where-Object { $_ -notin $S.NetworkKeep }) }
                    $result = Send-NetworkRequest @{ task = 'network'; lanIndex = $plan.LanIndex; disable = @($disable); dhcp = [bool]$plan.Static }
                    $S.NetworkLog = @($result.log)
                    if (-not $result.ok) { throw $result.error }
                    # A new address may take a moment: wait until the LAN's server answers again
                    $server = [Uri]$setup.server_url
                    for ($i = 0; $i -lt 30; $i++) {
                        $probe = New-Object Net.Sockets.TcpClient
                        try { if ($probe.ConnectAsync($server.Host, $server.Port).Wait(1000) -and $probe.Connected) { break } } catch {} finally { $probe.Close() }
                    }
                    Set-Step 'network' 'done' $S.T.net_done; Send-Progress 'network' 'done' ''
                }
            }
        }
    } catch { Set-Step 'network' 'failed' "$($_.Exception.Message)"; Send-Progress 'network' 'failed' "$($_.Exception.Message)" }

    # ---- 3. the launcher, from the LAN's own server
    try {
        Get-Process 'LANCommander.Launcher' -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path -like "$($S.LauncherDir)*" } |
            ForEach-Object { [void]$_.CloseMainWindow(); if (-not $_.WaitForExit(5000)) { $_.Kill() } }   # its settings and library are about to change
        $freshLauncher = -not (Test-Path -LiteralPath $exe)
        if (-not $freshLauncher) { Set-Step 'launcher' 'done' $S.T.launcher_present }
        else {
            Set-Step 'launcher' 'running' ($S.T.launcher_download -f 0); Send-Progress 'launcher' 'running' ''
            $zip = Join-Path $env:TEMP 'AlanbixPilote-launcher.zip'
            $download = [Net.HttpWebRequest]::Create("$($setup.server_url)/api/Launcher/Download?platform=Windows&architecture=x64")
            $download.Timeout = 30000; $download.ReadWriteTimeout = 60000
            $response = $download.GetResponse(); $total = $response.ContentLength
            $in = $response.GetResponseStream(); $out = [IO.File]::Create($zip)
            try {
                $buffer = New-Object byte[] 1048576; $done = 0
                while (($n = $in.Read($buffer, 0, $buffer.Length)) -gt 0) {
                    $out.Write($buffer, 0, $n); $done += $n
                    if ($total -gt 0) { $S.Progress = [int](100 * $done / $total); Set-Step 'launcher' 'running' ($S.T.launcher_download -f $S.Progress) }
                }
            } finally { $out.Dispose(); $in.Dispose(); $response.Dispose() }
            $S.Progress = -1; Set-Step 'launcher' 'running' $S.T.launcher_extract
            Add-Type -AssemblyName System.IO.Compression.FileSystem
            New-Item -ItemType Directory -Force -Path $S.LauncherDir | Out-Null
            $root = [IO.Path]::GetFullPath($S.LauncherDir).TrimEnd('\') + '\'
            $archive = [IO.Compression.ZipFile]::OpenRead($zip)
            try {
                foreach ($entry in $archive.Entries) {
                    $target = [IO.Path]::GetFullPath((Join-Path $S.LauncherDir $entry.FullName))
                    if (-not $target.StartsWith($root, [StringComparison]::OrdinalIgnoreCase)) { continue }   # an entry stays inside the folder
                    if ($entry.FullName.EndsWith('/')) { New-Item -ItemType Directory -Force -Path $target | Out-Null; continue }
                    New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
                    [IO.Compression.ZipFileExtensions]::ExtractToFile($entry, $target, $true)
                }
            } finally { $archive.Dispose() }
            Remove-Item -LiteralPath $zip -Force -ErrorAction SilentlyContinue
            Set-Step 'launcher' 'done' $S.T.launcher_done
        }
        # A games folder that exists is kept: the player chose it. Settings without one (a launcher only
        # ever opened, still on its default folder) are treated like no settings: the player chooses.
        $hasGamesFolder = @(Get-GamesDirs | Where-Object { Test-Path -LiteralPath $_ }).Count -gt 0
        if (-not $hasGamesFolder -and -not $S.GamesDir) {
            $S.Ask = 'folder'   # the window asks; the work waits for the answer
            while (-not $S.GamesDir) { Start-Sleep -Milliseconds 200 }
        }
        Set-LauncherSession $setup
        if (-not $S.NoShortcut) {
            $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'LANCommander.lnk'))
            $shortcut.TargetPath = $exe; $shortcut.WorkingDirectory = $S.LauncherDir; $shortcut.Save()
            # The launcher only declares its lancommander:// links to Windows the first time it is opened:
            # until then the links of Alanbix did nothing. Declared here, the same way, they work at once.
            $link = 'HKCU:\Software\Classes\lancommander'
            New-Item -Path "$link\DefaultIcon", "$link\shell\open\command" -Force | Out-Null
            Set-ItemProperty -LiteralPath $link -Name '(default)' -Value 'URL:LANCommander'
            Set-ItemProperty -LiteralPath $link -Name 'URL Protocol' -Value ''
            Set-ItemProperty -LiteralPath "$link\DefaultIcon" -Name '(default)' -Value "`"$exe`",0"
            Set-ItemProperty -LiteralPath "$link\shell\open\command" -Name '(default)' -Value "`"$exe`" `"%1`""
            # Its own links, on a run from the downloaded file: a run for a link has them already
            if ($S.ScriptFile -and -not $request) { try { Register-PiloteLink } catch {} }   # without them, the page only explains
        }
        Send-Progress 'launcher' 'done' ''
    } catch {
        Set-Step 'launcher' 'failed' $_.Exception.Message; Send-Progress 'launcher' 'failed' $_.Exception.Message
        Complete 'failed'; return
    }

    # The firewall is opened last, once the launcher and the games are there to be named
    function Open-Firewall {
        if (-not $networkOn) { return }
        try {
            $programs = @(Get-GamePrograms)
            $result = Send-NetworkRequest @{ task = 'firewall'; programs = $programs; folders = @(Get-GamesDirs) }
            $S.NetworkLog = @($S.NetworkLog) + @($result.log)
            if ($result.ok) { Set-Step 'network' 'done' ($S.T.net_done_firewall -f $programs.Count) }
            else { Set-Step 'network' 'failed' "$($result.error)"; Send-Progress 'network' 'failed' "$($result.error)" }
        } catch { Set-Step 'network' 'failed' "$($_.Exception.Message)" }
    }

    # ---- 4. the games of the player's tournaments, but the ones they removed: offered in the window, not installed again
    $games = @($setup.games)
    if ($request) {
        # The game asked for, into the player's library first (LANCommander only hands the launcher those): it is
        # no longer one the player removed
        $games = @($request.Ids | ForEach-Object { @{ id = $_; name = $lanGames[$_].name } })
        foreach ($id in $request.Ids) {
            try { Invoke-RestMethod -Method Post -Uri "$($setup.server_url)/api/Library/AddToLibrary/$id" -Headers @{ Authorization = "Bearer $($setup.token.access_token)" } -TimeoutSec 30 | Out-Null } catch {}
        }
        $memory.removed = @($memory.removed | Where-Object { $_ -notin $request.Ids }); Save-PiloteState $memory
    } else {
        $S.Offered = @($games | Where-Object { "$($_.id)".ToLower() -in @($memory.removed) })
        $games = @($games | Where-Object { "$($_.id)".ToLower() -notin @($memory.removed) })
    }
    if ($games.Count -eq 0) { Set-Step 'games' 'done' $S.T.games_none; Send-Progress 'games' 'done' ''; Open-Firewall; Complete 'ok'; return }
    $relayPort = 0
    try {
        Set-Step 'games' 'running' $S.T.games_sync; Send-Progress 'games' 'running' ''
        [void](Invoke-Launcher @('Sync'))
        # The installs go through the relay on this PC: it takes each game from another PC of the LAN when one shares
        # it. Without it, the launcher takes everything from the server, as before.
        try { Set-Relay $setup; $relayPort = [AlanbixPilote.Relay]::StartLauncher(); Set-ServerAddress "http://127.0.0.1:$relayPort" }
        catch { $relayPort = 0 }
        $ready = 0; $failed = @(); $i = 0
        foreach ($game in $games) {
            $i++; $S.Progress = [int](100 * ($i - 1) / $games.Count)
            Set-Step 'games' 'running' ($S.T.game_installing -f $game.name, $i, $games.Count)
            Send-Progress 'games' 'running' "$($game.name) ($i/$($games.Count))"
            # A game folder left by an earlier launcher is unknown to a launcher installed just now:
            # only a launcher that was already there is trusted on what it has installed
            if (-not $freshLauncher -and (Test-GameInstalled $game.id)) { $ready++; continue }
            # whatever goes wrong with the player's own zip, the game comes from the LAN as usual
            if ($relayPort) { try { Use-LocalZip $game ($S.T.zip_checking -f $game.name, $i, $games.Count) } catch {} }
            $size = Get-GameSize $setup $game.id; $drive = Get-GamesDrive
            $watch = @{ Free = $(if ($drive) { $drive.AvailableFreeSpace } else { 0 }); Told = 0; At = Get-Date }
            [void](Invoke-Launcher @('Install', '--GameId', $game.id) {
                $percent = -1
                if ($size -gt 0 -and $drive) {
                    $percent = [int][math]::Floor([math]::Max(0, [math]::Min(99, 100 * ($watch.Free - $drive.AvailableFreeSpace) / $size)))
                    $S.Progress = [int](100 * ($i - 1 + $percent / 100) / $games.Count)
                    $from = [AlanbixPilote.Relay]::Current
                    Set-Step 'games' 'running' (($S.T.game_installing_pct -f $game.name, $i, $games.Count, $percent) + $(if ([AlanbixPilote.Relay]::FromFile) { ' ' + $S.T.game_from_zip } elseif ($from) { ' ' + ($S.T.game_from_peer -f $from) }))
                }
                # Alanbix hears about it every ten points, and every five minutes at least: a long install is not a silent one
                if ($percent -ge $watch.Told + 10 -or ((Get-Date) - $watch.At).TotalSeconds -ge 300) {
                    if ($percent -ge 0) { $watch.Told = $percent - $percent % 10 }
                    $watch.At = Get-Date
                    Send-Progress 'games' 'running' ("$($game.name) ($i/$($games.Count))" + $(if ($percent -ge 0) { " $percent %" }))
                }
            })
            if (Test-GameInstalled $game.id) { $ready++ } else { $failed += $game.name }
        }
        $S.Progress = -1
        if ($relayPort) { Set-ServerAddress (Get-LauncherAddress $setup); [AlanbixPilote.Relay]::StopLauncher(); $relayPort = 0 }
        Open-Firewall
        if ($failed.Count) {
            $detail = $S.T.games_failed -f $ready, ($failed -join ', ')
            Set-Step 'games' 'failed' $detail; Send-Progress 'games' 'failed' ($failed -join ', '); Complete 'failed'
        } else {
            Set-Step 'games' 'done' ($S.T.games_done -f $ready); Send-Progress 'games' 'done' ''; Complete 'ok'
        }
    } catch {
        Set-Step 'games' 'failed' $_.Exception.Message; Send-Progress 'games' 'failed' $_.Exception.Message
        Complete 'failed'
    } finally {
        # Whatever happened, the launcher talks to the LAN's server again
        if ($relayPort) { try { Set-ServerAddress (Get-LauncherAddress $setup) } catch {}; [AlanbixPilote.Relay]::StopLauncher() }
    }
}

# ------------------------------------------------------------------ the window
[xml]$Xaml = @'
<Window xmlns="http://schemas.microsoft.com/winfx/2006/xaml/presentation" xmlns:x="http://schemas.microsoft.com/winfx/2006/xaml"
        Title="Alanbix Pilote" Width="470" SizeToContent="Height" ResizeMode="CanMinimize" WindowStartupLocation="CenterScreen"
        Background="#0E1220" FontFamily="Segoe UI" UseLayoutRounding="True" TextOptions.TextFormattingMode="Display">
  <Window.Resources>
    <Style x:Key="Btn" TargetType="Button">
      <Setter Property="Foreground" Value="#E8EBF5"/>
      <Setter Property="Background" Value="#1C2236"/>
      <Setter Property="BorderBrush" Value="#2B3350"/>
      <Setter Property="FontSize" Value="13"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
      <Setter Property="Padding" Value="16,8"/>
      <Setter Property="Margin" Value="8,0,0,0"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="Button">
            <Border x:Name="B" Background="{TemplateBinding Background}" BorderBrush="{TemplateBinding BorderBrush}" BorderThickness="1" CornerRadius="9" Padding="{TemplateBinding Padding}">
              <ContentPresenter HorizontalAlignment="Center" VerticalAlignment="Center"/>
            </Border>
            <ControlTemplate.Triggers>
              <Trigger Property="IsMouseOver" Value="True"><Setter TargetName="B" Property="Opacity" Value="0.86"/></Trigger>
              <Trigger Property="IsEnabled" Value="False"><Setter TargetName="B" Property="Opacity" Value="0.45"/></Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
    <Style x:Key="Chk" TargetType="CheckBox">
      <Setter Property="Foreground" Value="#C3C9DB"/>
      <Setter Property="FontSize" Value="12.5"/>
      <Setter Property="Margin" Value="2,6,0,0"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="CheckBox">
            <Grid Background="Transparent">
              <Grid.ColumnDefinitions><ColumnDefinition Width="Auto"/><ColumnDefinition Width="*"/></Grid.ColumnDefinitions>
              <Border x:Name="Box" Width="17" Height="17" CornerRadius="5" BorderThickness="1.5" BorderBrush="#4A5375" Background="#0E1220" VerticalAlignment="Top" Margin="0,0,9,0">
                <Path x:Name="Mark" Data="M2.5,7 L5.5,10 L11,3.5" Stroke="White" StrokeThickness="2" StrokeStartLineCap="Round" StrokeEndLineCap="Round" StrokeLineJoin="Round" Visibility="Collapsed"/>
              </Border>
              <ContentPresenter Grid.Column="1" VerticalAlignment="Center"/>
            </Grid>
            <ControlTemplate.Triggers>
              <Trigger Property="IsChecked" Value="True">
                <Setter TargetName="Box" Property="Background" Value="#4C6FFF"/>
                <Setter TargetName="Box" Property="BorderBrush" Value="#4C6FFF"/>
                <Setter TargetName="Mark" Property="Visibility" Value="Visible"/>
              </Trigger>
              <Trigger Property="IsKeyboardFocused" Value="True"><Setter TargetName="Box" Property="BorderBrush" Value="#9DB1FF"/></Trigger>
            </ControlTemplate.Triggers>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
    <Style x:Key="Link" TargetType="Button">
      <Setter Property="Foreground" Value="#7C97FF"/>
      <Setter Property="FontSize" Value="12"/>
      <Setter Property="FontWeight" Value="SemiBold"/>
      <Setter Property="Cursor" Value="Hand"/>
      <Setter Property="Margin" Value="0,0,18,0"/>
      <Setter Property="Template">
        <Setter.Value><ControlTemplate TargetType="Button"><ContentPresenter/></ControlTemplate></Setter.Value>
      </Setter>
    </Style>
    <Style TargetType="ScrollBar">
      <Setter Property="Width" Value="8"/>
      <Setter Property="MinWidth" Value="8"/>
      <Setter Property="Template">
        <Setter.Value>
          <ControlTemplate TargetType="ScrollBar">
            <Track x:Name="PART_Track" IsDirectionReversed="True">
              <Track.Thumb>
                <Thumb>
                  <Thumb.Template><ControlTemplate TargetType="Thumb"><Border CornerRadius="4" Background="#3A4262"/></ControlTemplate></Thumb.Template>
                </Thumb>
              </Track.Thumb>
            </Track>
          </ControlTemplate>
        </Setter.Value>
      </Setter>
    </Style>
  </Window.Resources>
  <Border x:Name="Root" Background="#0E1220">
    <ScrollViewer VerticalScrollBarVisibility="Auto">
    <StackPanel Margin="26,24,26,22">
      <StackPanel Orientation="Horizontal">
        <Border Width="40" Height="40" CornerRadius="12">
          <Border.Background>
            <LinearGradientBrush StartPoint="0,0" EndPoint="1,1"><GradientStop Color="#5B7CFF" Offset="0"/><GradientStop Color="#8A5BFF" Offset="1"/></LinearGradientBrush>
          </Border.Background>
          <Path Data="M9,21 L20,9 L31,21 M14,26 L20,20 L26,26" Stroke="White" StrokeThickness="2.6" StrokeStartLineCap="Round" StrokeEndLineCap="Round" StrokeLineJoin="Round"/>
        </Border>
        <StackPanel Margin="13,0,0,0" VerticalAlignment="Center">
          <TextBlock FontSize="19" FontWeight="Bold" Foreground="#F3F5FB"><Run Text="ALANBIX" Foreground="#7C97FF"/><Run Text=" Pilote"/></TextBlock>
          <TextBlock x:Name="Subtitle" Foreground="#8D95AE" FontSize="12.5" Margin="0,1,0,0"/>
        </StackPanel>
      </StackPanel>
      <Border Margin="0,20,0,0" CornerRadius="13" Background="#161B2C" BorderBrush="#242B42" BorderThickness="1" Padding="16,6">
        <StackPanel x:Name="Steps"/>
      </Border>
      <Grid x:Name="Track" Height="5" Margin="0,16,0,0">
        <Border CornerRadius="2.5" Background="#1D2439"/>
        <Border x:Name="Fill" CornerRadius="2.5" Background="#5B7CFF" HorizontalAlignment="Left" Width="0"/>
      </Grid>
      <Border x:Name="NetPanel" Visibility="Collapsed" Margin="0,16,0,0" CornerRadius="13" Background="#161B2C" BorderBrush="#5B7CFF" BorderThickness="1" Padding="16,13">
        <StackPanel>
          <TextBlock x:Name="NetTitle" FontSize="14" FontWeight="SemiBold" Foreground="#F3F5FB"/>
          <TextBlock x:Name="NetLines" TextWrapping="Wrap" Foreground="#C3C9DB" FontSize="12.5" Margin="0,7,0,0" LineHeight="19"/>
          <StackPanel x:Name="NetCardsBlock" Margin="0,7,0,0">
            <TextBlock x:Name="NetCardsLabel" TextWrapping="Wrap" Foreground="#C3C9DB" FontSize="12.5"/>
            <StackPanel x:Name="NetCards" Margin="10,0,0,0"/>
          </StackPanel>
          <TextBlock x:Name="NetUndo" TextWrapping="Wrap" Foreground="#8D95AE" FontSize="12" Margin="0,7,0,0"/>
          <StackPanel Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,12,0,0">
            <Button x:Name="NetSkip" Style="{StaticResource Btn}"/>
            <Button x:Name="NetApply" Style="{StaticResource Btn}" Background="#4C6FFF" BorderBrush="#4C6FFF" Foreground="White"/>
          </StackPanel>
        </StackPanel>
      </Border>
      <Border x:Name="CleanPanel" Visibility="Collapsed" Margin="0,16,0,0" CornerRadius="13" Background="#161B2C" BorderBrush="#5B7CFF" BorderThickness="1" Padding="16,13">
        <StackPanel>
          <TextBlock x:Name="CleanTitle" FontSize="14" FontWeight="SemiBold" Foreground="#F3F5FB"/>
          <StackPanel x:Name="CleanChoices" Margin="0,3,0,0"/>
          <TextBlock x:Name="CleanNote" TextWrapping="Wrap" Foreground="#8D95AE" FontSize="12" Margin="0,10,0,0"/>
          <StackPanel Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,12,0,0">
            <Button x:Name="CleanCancel" Style="{StaticResource Btn}"/>
            <Button x:Name="CleanGo" Style="{StaticResource Btn}" Background="#4C6FFF" BorderBrush="#4C6FFF" Foreground="White"/>
          </StackPanel>
        </StackPanel>
      </Border>
      <Border x:Name="ApprovePanel" Visibility="Collapsed" Margin="0,16,0,0" CornerRadius="13" Background="#161B2C" BorderBrush="#5B7CFF" BorderThickness="1" Padding="16,13">
        <StackPanel>
          <TextBlock x:Name="ApproveTitle" FontSize="14" FontWeight="SemiBold" Foreground="#F3F5FB"/>
          <TextBlock x:Name="ApproveText" TextWrapping="Wrap" Foreground="#C3C9DB" FontSize="12.5" Margin="0,7,0,0" LineHeight="19"/>
          <TextBlock x:Name="ApproveWord" HorizontalAlignment="Center" FontSize="26" FontWeight="ExtraBold" Foreground="#F3F5FB" Margin="0,10,0,0"/>
          <StackPanel Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,12,0,0">
            <Button x:Name="OpenPage" Style="{StaticResource Btn}"/>
          </StackPanel>
        </StackPanel>
      </Border>
      <Border x:Name="ReqPanel" Visibility="Collapsed" Margin="0,16,0,0" CornerRadius="13" Background="#161B2C" BorderBrush="#5B7CFF" BorderThickness="1" Padding="16,13">
        <StackPanel>
          <TextBlock x:Name="ReqTitle" FontSize="14" FontWeight="SemiBold" Foreground="#F3F5FB"/>
          <TextBlock x:Name="ReqText" TextWrapping="Wrap" Foreground="#C3C9DB" FontSize="12.5" Margin="0,7,0,0" LineHeight="19"/>
          <StackPanel x:Name="ReqChoices" Margin="0,3,0,0"/>
          <TextBlock x:Name="ReqNote" TextWrapping="Wrap" Foreground="#8D95AE" FontSize="12" Margin="0,10,0,0"/>
          <StackPanel Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,12,0,0">
            <Button x:Name="ReqCancel" Style="{StaticResource Btn}"/>
            <Button x:Name="ReqGo" Style="{StaticResource Btn}" Background="#4C6FFF" BorderBrush="#4C6FFF" Foreground="White"/>
          </StackPanel>
        </StackPanel>
      </Border>
      <Border x:Name="OfferPanel" Visibility="Collapsed" Margin="0,16,0,0" CornerRadius="13" Background="#161B2C" BorderBrush="#242B42" BorderThickness="1" Padding="16,11">
        <StackPanel>
          <TextBlock x:Name="OfferText" TextWrapping="Wrap" Foreground="#C3C9DB" FontSize="12.5" LineHeight="19"/>
          <StackPanel Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,10,0,0">
            <Button x:Name="OfferGo" Style="{StaticResource Btn}"/>
          </StackPanel>
        </StackPanel>
      </Border>
      <Border x:Name="ZipsPanel" Visibility="Collapsed" Margin="0,16,0,0" CornerRadius="13" Background="#161B2C" BorderBrush="#242B42" BorderThickness="1" Padding="16,11">
        <StackPanel>
          <TextBlock x:Name="ZipsText" TextWrapping="Wrap" Foreground="#C3C9DB" FontSize="12.5" LineHeight="19"/>
          <StackPanel Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,10,0,0">
            <Button x:Name="ZipsGo" Style="{StaticResource Btn}"/>
          </StackPanel>
        </StackPanel>
      </Border>
      <Border x:Name="SharePanel" Visibility="Collapsed" Margin="0,16,0,0" CornerRadius="13" Background="#161B2C" BorderBrush="#242B42" BorderThickness="1" Padding="16,9,16,11">
        <StackPanel>
          <CheckBox x:Name="ShareBox" Style="{StaticResource Chk}"><TextBlock x:Name="ShareLabel" TextWrapping="Wrap" FontWeight="SemiBold" Foreground="#F3F5FB"/></CheckBox>
          <TextBlock x:Name="ShareNote" TextWrapping="Wrap" Foreground="#8D95AE" FontSize="12" Margin="28,3,0,0"/>
          <TextBlock x:Name="KeepOpen" Visibility="Collapsed" TextWrapping="Wrap" Foreground="#C3C9DB" FontSize="12.5" Margin="28,7,0,0"/>
        </StackPanel>
      </Border>
      <Border x:Name="ClosePanel" Visibility="Collapsed" Margin="0,16,0,0" CornerRadius="13" Background="#161B2C" BorderBrush="#5B7CFF" BorderThickness="1" Padding="16,13">
        <StackPanel>
          <TextBlock x:Name="CloseText" TextWrapping="Wrap" Foreground="#C3C9DB" FontSize="12.5" LineHeight="19"/>
          <StackPanel Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,12,0,0">
            <Button x:Name="CloseGo" Style="{StaticResource Btn}"/>
            <Button x:Name="CloseMin" Style="{StaticResource Btn}" IsDefault="True" Background="#4C6FFF" BorderBrush="#4C6FFF" Foreground="White"/>
          </StackPanel>
        </StackPanel>
      </Border>
      <TextBlock x:Name="Footer" TextWrapping="Wrap" Foreground="#8D95AE" FontSize="12" Margin="2,14,0,0"/>
      <WrapPanel Margin="2,10,0,0">
        <Button x:Name="FreeSpace" Style="{StaticResource Link}" Visibility="Collapsed"/>
        <Button x:Name="Clean" Style="{StaticResource Link}" Visibility="Collapsed"/>
        <Button x:Name="Details" Style="{StaticResource Link}" Visibility="Collapsed"/>
      </WrapPanel>
      <Border x:Name="DetailsPanel" Visibility="Collapsed" Margin="0,10,0,0" CornerRadius="10" Background="#12172A" BorderBrush="#242B42" BorderThickness="1" Padding="12,9,6,9">
        <ScrollViewer MaxHeight="150" VerticalScrollBarVisibility="Auto">
          <TextBlock x:Name="DetailsText" TextWrapping="Wrap" Foreground="#C3C9DB" FontSize="12" LineHeight="18" Margin="0,0,8,0"/>
        </ScrollViewer>
      </Border>
      <StackPanel Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,18,0,0">
        <Button x:Name="Retry" Style="{StaticResource Btn}" Visibility="Collapsed"/>
        <Button x:Name="Open" Style="{StaticResource Btn}" Visibility="Collapsed" Background="#4C6FFF" BorderBrush="#4C6FFF" Foreground="White"/>
        <Button x:Name="Close" Style="{StaticResource Btn}"/>
      </StackPanel>
    </StackPanel>
    </ScrollViewer>
  </Border>
</Window>
'@
$Window = [Windows.Markup.XamlReader]::Load((New-Object Xml.XmlNodeReader $Xaml))
# On a small screen the window grows with its panels: it never gets taller than the screen (its content
# scrolls then), and it moves up rather than let its buttons slip under the taskbar
$Window.MaxHeight = [Windows.SystemParameters]::WorkArea.Height

# With errors set to stop, any error inside one of the window's handlers (a refresh, a click) leaves ShowDialog
# and ends the script: the window vanished without a word while the work went on behind. Each handler goes
# through here: what failed is kept in a file (the first ones only: a refresh runs eight times a second)
# and the window stays.
$ErrorLog = Join-Path $env:TEMP 'AlanbixPilote-errors.log'
$script:ErrorsKept = 0
function Invoke-Safely([string]$Where, [scriptblock]$Action) {
    try { & $Action }
    catch {
        $script:ErrorsKept++
        if ($script:ErrorsKept -le 20) {
            try {
                $line = '{0}  {1}: {2} | {3}' -f (Get-Date).ToString('s'), $Where, $_.Exception.Message, ("$($_.InvocationInfo.PositionMessage)" -replace '\s+', ' ')
                Add-Content -LiteralPath $ErrorLog -Value $line -Encoding UTF8
            } catch {}
        }
    }
}

$Window.Add_SizeChanged({
    Invoke-Safely 'size' {
        $area = [Windows.SystemParameters]::WorkArea
        if ($Window.Top + $Window.ActualHeight -gt $area.Bottom) { $Window.Top = [math]::Max($area.Top, $area.Bottom - $Window.ActualHeight) }
    }
})
$UI = @{}
foreach ($name in 'Root', 'Subtitle', 'Steps', 'Track', 'Fill', 'ApprovePanel', 'ApproveTitle', 'ApproveText', 'ApproveWord', 'OpenPage', 'Footer', 'Retry', 'Open', 'Close',
                  'NetPanel', 'NetTitle', 'NetLines', 'NetCardsBlock', 'NetCardsLabel', 'NetCards', 'NetUndo', 'NetSkip', 'NetApply',
                  'Clean', 'CleanPanel', 'CleanTitle', 'CleanChoices', 'CleanNote', 'CleanCancel', 'CleanGo',
                  'Details', 'DetailsPanel', 'DetailsText', 'ReqPanel', 'ReqTitle', 'ReqText', 'ReqChoices', 'ReqNote', 'ReqCancel', 'ReqGo',
                  'OfferPanel', 'OfferText', 'OfferGo', 'ZipsPanel', 'ZipsText', 'ZipsGo', 'FreeSpace', 'SharePanel', 'ShareBox', 'ShareLabel', 'ShareNote', 'KeepOpen', 'ClosePanel', 'CloseText', 'CloseGo', 'CloseMin') { $UI[$name] = $Window.FindName($name) }
$UI.Subtitle.Text = $T.subtitle; $UI.Footer.Text = $T.footer
$UI.ApproveTitle.Text = $T.approve_title; $UI.ApproveText.Text = $T.approve_text; $UI.OpenPage.Content = $T.btn_open_page
$UI.Retry.Content = $T.btn_retry; $UI.Open.Content = $T.btn_open; $UI.Close.Content = $T.btn_close
$UI.KeepOpen.Text = $T.share_keep_open; $UI.CloseGo.Content = $T.btn_close; $UI.CloseMin.Content = $T.btn_minimize
$UI.NetTitle.Text = $T.net_plan_title; $UI.NetUndo.Text = $T.net_plan_undo
$UI.NetSkip.Content = $T.btn_skip; $UI.NetApply.Content = $T.btn_apply
$UI.Clean.Content = $T.btn_clean; $UI.CleanTitle.Text = $T.clean_title; $UI.CleanNote.Text = $T.clean_note
$UI.CleanCancel.Content = $T.btn_cancel; $UI.CleanGo.Content = $T.btn_clean_go
$UI.NetCardsLabel.Text = [char]0x2022 + ' ' + $T.net_plan_cards; $UI.Details.Content = $T.btn_details
$UI.ReqCancel.Content = $T.btn_cancel; $UI.OfferGo.Content = $T.btn_offer; $UI.FreeSpace.Content = $T.btn_free_space
$UI.ShareLabel.Text = $T.share_box

function New-Brush([string]$Hex) { New-Object Windows.Media.SolidColorBrush ([Windows.Media.ColorConverter]::ConvertFromString($Hex)) }
$Brush = @{ Dim = New-Brush '#3A4262'; Accent = New-Brush '#5B7CFF'; Ok = New-Brush '#10B981'; Bad = New-Brush '#EF4444'
            Text = New-Brush '#F3F5FB'; Muted = New-Brush '#8D95AE'; White = New-Brush '#FFFFFF'; None = [Windows.Media.Brushes]::Transparent }

# One row per step: a round mark, a title, a line of detail
$Rows = [ordered]@{}
foreach ($name in 'pair', 'network', 'launcher', 'games') {
    $grid = New-Object Windows.Controls.Grid; $grid.Margin = '0,10,0,10'
    foreach ($w in 'Auto', '*') { $c = New-Object Windows.Controls.ColumnDefinition; $c.Width = $w; [void]$grid.ColumnDefinitions.Add($c) }
    $mark = New-Object Windows.Controls.Grid; $mark.Width = 24; $mark.Height = 24; $mark.VerticalAlignment = 'Top'; $mark.Margin = '0,1,13,0'
    $ring = New-Object Windows.Shapes.Ellipse; $ring.StrokeThickness = 2
    $dot = New-Object Windows.Shapes.Ellipse; $dot.Width = 8; $dot.Height = 8
    $check = New-Object Windows.Shapes.Path; $check.Data = [Windows.Media.Geometry]::Parse('M6.5,12.5 L10.5,16.5 L17.5,8.5')
    $check.Stroke = $Brush.White; $check.StrokeThickness = 2.3; $check.StrokeStartLineCap = 'Round'; $check.StrokeEndLineCap = 'Round'; $check.StrokeLineJoin = 'Round'
    $cross = New-Object Windows.Shapes.Path; $cross.Data = [Windows.Media.Geometry]::Parse('M8.5,8.5 L15.5,15.5 M15.5,8.5 L8.5,15.5')
    $cross.Stroke = $Brush.White; $cross.StrokeThickness = 2.3; $cross.StrokeStartLineCap = 'Round'; $cross.StrokeEndLineCap = 'Round'
    $dash = New-Object Windows.Shapes.Path; $dash.Data = [Windows.Media.Geometry]::Parse('M8,12 L16,12')   # a step that was skipped
    $dash.Stroke = $Brush.Muted; $dash.StrokeThickness = 2.3; $dash.StrokeStartLineCap = 'Round'; $dash.StrokeEndLineCap = 'Round'
    foreach ($shape in $ring, $dot, $check, $cross, $dash) { [void]$mark.Children.Add($shape) }
    $text = New-Object Windows.Controls.StackPanel; [Windows.Controls.Grid]::SetColumn($text, 1)
    $title = New-Object Windows.Controls.TextBlock; $title.Text = $T["step_$name"]; $title.FontSize = 14; $title.FontWeight = 'SemiBold'
    $detail = New-Object Windows.Controls.TextBlock; $detail.FontSize = 12.5; $detail.TextWrapping = 'Wrap'; $detail.Margin = '0,2,0,0'
    [void]$text.Children.Add($title); [void]$text.Children.Add($detail)
    [void]$grid.Children.Add($mark); [void]$grid.Children.Add($text); [void]$UI.Steps.Children.Add($grid)
    $Rows[$name] = @{ Ring = $ring; Dot = $dot; Check = $check; Cross = $cross; Dash = $dash; Title = $title; Detail = $detail }
}

function Save-Picture([string]$Path) {
    $Window.UpdateLayout()
    $picture = New-Object Windows.Media.Imaging.RenderTargetBitmap ([int]$UI.Root.ActualWidth), ([int]$UI.Root.ActualHeight), 96, 96, ([Windows.Media.PixelFormats]::Pbgra32)
    $picture.Render($UI.Root)
    $png = New-Object Windows.Media.Imaging.PngBitmapEncoder; [void]$png.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($picture))
    $file = [IO.File]::Create($Path); try { $png.Save($file) } finally { $file.Dispose() }
}

# The folder question, asked with the dialog of today's Windows (the one Windows Forms offers is the small
# tree of Windows XP). Gives nothing when the player cancels. Falls back on the old dialog if the new one
# cannot be built on this PC.
function Select-Folder([string]$Title, [string]$Start, [IntPtr]$Owner) {
    try {
        if (-not ('AlanbixPilote.FolderPicker' -as [type])) {
            Add-Type -TypeDefinition @'
using System;
using System.Runtime.InteropServices;
namespace AlanbixPilote {
    [ComImport, Guid("DC1C5A9C-E88A-4DDE-A5A1-60F82A20AEF7")] class FileOpenDialog { }
    [ComImport, Guid("43826D1E-E718-42EE-BC55-A1E261C37BFE"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IShellItem {
        void BindToHandler(IntPtr pbc, ref Guid bhid, ref Guid riid, out IntPtr ppv);
        void GetParent(out IShellItem ppsi);
        void GetDisplayName(uint sigdnName, [MarshalAs(UnmanagedType.LPWStr)] out string ppszName);
    }
    [ComImport, Guid("42F85136-DB7E-439C-85F1-E4075D135FC8"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IFileDialog {
        [PreserveSig] int Show(IntPtr parent);
        void SetFileTypes(uint cFileTypes, IntPtr rgFilterSpec);
        void SetFileTypeIndex(uint iFileType);
        void GetFileTypeIndex(out uint piFileType);
        void Advise(IntPtr pfde, out uint pdwCookie);
        void Unadvise(uint dwCookie);
        void SetOptions(uint fos);
        void GetOptions(out uint pfos);
        void SetDefaultFolder(IShellItem psi);
        void SetFolder(IShellItem psi);
        void GetFolder(out IShellItem ppsi);
        void GetCurrentSelection(out IShellItem ppsi);
        void SetFileName([MarshalAs(UnmanagedType.LPWStr)] string pszName);
        void GetFileName([MarshalAs(UnmanagedType.LPWStr)] out string pszName);
        void SetTitle([MarshalAs(UnmanagedType.LPWStr)] string pszTitle);
        void SetOkButtonLabel([MarshalAs(UnmanagedType.LPWStr)] string pszText);
        void SetFileNameLabel([MarshalAs(UnmanagedType.LPWStr)] string pszLabel);
        void GetResult(out IShellItem ppsi);
    }
    public static class FolderPicker {
        [DllImport("shell32.dll", CharSet = CharSet.Unicode, PreserveSig = false)]
        static extern void SHCreateItemFromParsingName(string pszPath, IntPtr pbc, [MarshalAs(UnmanagedType.LPStruct)] Guid riid, out IShellItem ppv);
        public static string Pick(IntPtr owner, string title, string start) {
            IFileDialog dialog = (IFileDialog)new FileOpenDialog();
            uint options; dialog.GetOptions(out options);
            dialog.SetOptions(options | 0x20 | 0x40);   // folders only, and only real ones
            dialog.SetTitle(title);
            IShellItem folder; SHCreateItemFromParsingName(start, IntPtr.Zero, typeof(IShellItem).GUID, out folder);
            dialog.SetFolder(folder);
            if (dialog.Show(owner) != 0) return null;   // cancelled
            IShellItem result; dialog.GetResult(out result);
            string path; result.GetDisplayName(0x80058000, out path);   // its path on the disk
            return path;
        }
    }
}
'@
        }
        return [AlanbixPilote.FolderPicker]::Pick($Owner, $Title, $Start)
    } catch {
        $dialog = New-Object Windows.Forms.FolderBrowserDialog
        $dialog.Description = $Title; $dialog.ShowNewFolderButton = $true; $dialog.SelectedPath = $Start
        if ($dialog.ShowDialog() -eq 'OK') { return $dialog.SelectedPath }
    }
}

# The player's answer to the network panel, with the cards left ticked (the work waits for the answer: it comes last)
function Send-NetworkAnswer([string]$Answer) {
    $S.NetworkDisable = @($UI.NetCards.Children | Where-Object { $_.IsChecked } | ForEach-Object { "$($_.Tag)" })
    $UI.NetPanel.Visibility = 'Collapsed'
    $S.NetworkAnswer = $Answer
}

# After the LAN: one box for each thing this script can take back, the games unticked because deleting
# them also deletes what a game keeps in its own folder
function Show-CleanPanel {
    $choices = @()
    if ($S.ScriptFile -and (Test-Path -LiteralPath $S.StateFile)) { $choices += @{ Key = 'network'; Text = $T.clean_network; On = $true } }
    if (Test-Path -LiteralPath (Join-Path $LauncherDir 'LANCommander.Launcher.exe')) { $choices += @{ Key = 'launcher'; Text = $T.clean_launcher; On = $true } }
    if (@($S.InstalledGames).Count) { $choices += @{ Key = 'games'; Text = ($T.clean_games -f (@($S.InstalledGames) -join ', ')); On = $false } }
    $UI.CleanChoices.Children.Clear()
    foreach ($choice in $choices) {
        $label = New-Object Windows.Controls.TextBlock; $label.Text = $choice.Text; $label.TextWrapping = 'Wrap'
        $box = New-Object Windows.Controls.CheckBox; $box.Style = $Window.FindResource('Chk')
        $box.Content = $label; $box.Tag = $choice.Key; $box.IsChecked = $choice.On
        [void]$UI.CleanChoices.Children.Add($box)
    }
    $UI.CleanPanel.Visibility = 'Visible'
}
# Starts the cleaning with the boxes left ticked; it runs beside the window, like the rest of the work
function Start-Clean {
    $ticked = @($UI.CleanChoices.Children | Where-Object { $_.IsChecked } | ForEach-Object { "$($_.Tag)" })
    $UI.CleanPanel.Visibility = 'Collapsed'
    if (-not $ticked.Count) { return }
    $S.CleanResult = $null; $S.CleanState = ''
    $S.Clean = @{ Network = 'network' -in $ticked; Launcher = 'launcher' -in $ticked; Games = 'games' -in $ticked }
    if ($script:Runner) { $script:Runner.Dispose() }
    $script:Runner = [powershell]::Create().AddScript($Work).AddArgument($S)
    [void]$script:Runner.BeginInvoke()
}

function Show-Front {
    if ($Window.WindowState -eq 'Minimized') { $Window.WindowState = 'Normal' }
    $Window.Topmost = $true; [void]$Window.Activate(); $Window.Topmost = $false
}

# What a link (or a button of this window) asks, shown for the player's yes: one game to install, or the
# installed games to tick for removal. Nothing is done before the answer.
function Show-RequestPanel {
    $confirm = $S.Confirm
    $UI.ReqChoices.Children.Clear(); $UI.ReqGo.Visibility = 'Visible'; $UI.ReqNote.Text = ''
    if ($confirm.Kind -eq 'install') {
        $UI.ReqTitle.Text = $T.req_install_title; $UI.ReqGo.Content = $T.btn_install
        $UI.ReqText.Text = $T.req_install_text -f (@($confirm.Names) -join ', ')
    } else {
        $games = @($confirm.Games)
        $UI.ReqTitle.Text = $T.free_title; $UI.ReqGo.Content = $T.btn_uninstall
        $UI.ReqText.Text = if ($games.Count) { $T.free_text } else { $T.free_none }
        foreach ($game in $games) {
            $label = New-Object Windows.Controls.TextBlock; $label.Text = $game.Label; $label.TextWrapping = 'Wrap'
            $box = New-Object Windows.Controls.CheckBox; $box.Style = $Window.FindResource('Chk')
            $box.Content = $label; $box.Tag = $game.Path; $box.IsChecked = [bool]$game.Ticked
            [void]$UI.ReqChoices.Children.Add($box)
        }
        $UI.ReqNote.Text = (@($confirm.Disk, $(if ($games.Count) { $T.free_note })) | Where-Object { $_ }) -join "`n"
        if (-not $games.Count) { $UI.ReqGo.Visibility = 'Collapsed' }
    }
    $UI.ReqNote.Visibility = if ($UI.ReqNote.Text) { 'Visible' } else { 'Collapsed' }
    $UI.ReqPanel.Visibility = 'Visible'
    Show-Front
}
function Send-RequestAnswer([bool]$Go) {
    $ticked = @($UI.ReqChoices.Children | Where-Object { $_.IsChecked } | ForEach-Object { "$($_.Tag)" })
    $UI.ReqPanel.Visibility = 'Collapsed'
    $S.ConfirmAnswer = if (-not $Go) { 'cancel' } elseif ($S.Confirm.Kind -eq 'install') { 'go' } elseif ($ticked.Count) { $ticked } else { 'cancel' }
}

# Started again while this window is open (a second link, the file run twice): the other one wrote its request
# here and left. This window comes to the front and takes the request once the work in hand is over.
$RequestFile = Join-Path $PiloteHome 'request.txt'
Remove-Item -LiteralPath $RequestFile -Force -ErrorAction SilentlyContinue   # one left from before is no request
$script:Waiting = $null

# "Share my games with the LAN": ticked by default (sharing is usual at a LAN), unticked is remembered on this PC.
# The relay serves the copies while this window is open, from the port the network step opened to the LAN's own
# network (without that step, nothing could reach it).
$ShareMark = Join-Path $PiloteHome 'share.off'
$S.Share = -not (Test-Path -LiteralPath $ShareMark)
$script:CopyCount = 0
$script:ShareAllowed = $false
$script:ShareBlocked = $false
$script:ShareIp = $null
$script:ShareWifi = $false
function Update-Sharing {
    if (-not $S.RelaySet) { return }
    # Every two minutes Alanbix hears from this PC, and answers whether the organisers still let the PCs share and
    # whether the player is in a match; every thirty seconds during a match, to share again soon after it
    if (($script:Tick % 1000) -eq 500 -or ([AlanbixPilote.Relay]::Paused -and ($script:Tick % 250) -eq 125)) { [AlanbixPilote.Relay]::SendState($null, $null) }
    if (-not [AlanbixPilote.Relay]::Allowed) {
        # The organisers turned game sharing between PCs off (before this window opened, or since): nothing offered,
        # nothing served, and the copies kept for the others give their room back (the box to drop them is hidden)
        if ([AlanbixPilote.Relay]::ShareUrl) {
            [AlanbixPilote.Relay]::StopSharing(); [void][AlanbixPilote.Relay]::DropAll('freed'); $script:CopyCount = 0
        }
        $UI.SharePanel.Visibility = 'Collapsed'
        return
    }
    if (($script:Tick % 16) -eq 1) {
        # The LAN side never listens before the network step made its firewall rule, nor while a Block rule on
        # PowerShell keeps the other PCs out: Windows would only ask its question, and the copies serve no one
        $rules = if ($ShareOn) { @() } else { Get-FirewallRules }
        $script:ShareBlocked = -not $ShareOn -and @(Get-PowerShellBlocks $rules).Count -gt 0
        $script:ShareAllowed = $ShareOn -or (-not $script:ShareBlocked -and (Test-ShareRule $rules))
        $script:CopyCount = @([AlanbixPilote.Relay]::Games()).Count
        # The card that leads to the LAN's server, looked at again as cables come and go: on Wi-Fi, this PC takes
        # the games of the others but does not share its own
        $script:ShareIp = if ($ShareOn) { $ShareOn } else { [AlanbixPilote.Relay]::LanAddress(([Uri]"$($S.Setup.server_url)").Host) }
        $script:ShareWifi = -not $ShareOn -and $script:ShareIp -and [AlanbixPilote.Relay]::Wireless($script:ShareIp)
    }
    $relay = [AlanbixPilote.Relay]
    $serve = $S.Share -and $script:ShareAllowed -and -not $script:ShareWifi -and $script:ShareIp
    if ($serve -and -not $relay::ShareUrl) {
        [void]$relay::StartSharing("http://$($script:ShareIp):$($relay::SharePort)", $(if ($ShareOn) { $ShareOn } else { $null }))
    } elseif (-not $serve -and $relay::ShareUrl) { $relay::StopSharing() }
    $UI.SharePanel.Visibility = 'Visible'
    if ($UI.ShareBox.IsChecked -ne $S.Share) { $UI.ShareBox.IsChecked = $S.Share }
    $UI.ShareNote.Text = if ($script:ShareBlocked) { $T.share_blocked }
        elseif (-not $script:ShareAllowed) { $T.share_needs_network }
        elseif ($script:ShareWifi) { $T.share_wifi }
        elseif ($relay::ShareUrl -and $relay::Paused) { $T.share_paused }
        elseif ($relay::ShareUrl) { $T.share_on -f $script:CopyCount, (Get-Size ($relay::CopiesSize())), $relay::Sent, $relay::Sending }
        else { $T.share_off }
    # Once the games are ready, the moment players close the window: it serves the others as long as it stays open
    $keep = $S.Finished -eq 'ok' -and $relay::ShareUrl -and -not $relay::Paused -and $script:CopyCount -and $UI.ClosePanel.Visibility -ne 'Visible'
    $UI.KeepOpen.Visibility = if ($keep) { 'Visible' } else { 'Collapsed' }
}
function Get-Size([long]$Bytes) {
    if ($Bytes -ge 1e9) { $T.size_gb -f [math]::Round($Bytes / 1e9, 1) } else { $T.size_mb -f [math]::Round($Bytes / 1e6) }
}
function Switch-Sharing([bool]$On) {
    if ($On -eq $S.Share) { return }
    $S.Share = $On
    try {
        if ($On) { Remove-Item -LiteralPath $ShareMark -Force -ErrorAction SilentlyContinue }
        else { New-Item -ItemType Directory -Force -Path $PiloteHome | Out-Null; Set-Content -LiteralPath $ShareMark -Value '1' -Encoding ASCII }
    } catch {}
    if (-not $On -and $S.RelaySet) {
        # Unticked: the copies kept for the others have no use left, the room comes back
        [AlanbixPilote.Relay]::StopSharing(); [void][AlanbixPilote.Relay]::DropAll('freed'); $script:CopyCount = 0
    }
    $script:Tick = 0   # the next refresh looks again at once
}

$script:Tick = 0
function Update-Window {
    $script:Tick++
    Update-Sharing
    if (Test-Path -LiteralPath $RequestFile) {
        $text = "$(Get-Content -LiteralPath $RequestFile -Raw -ErrorAction SilentlyContinue)"
        Remove-Item -LiteralPath $RequestFile -Force -ErrorAction SilentlyContinue
        Show-Front
        $asked = ConvertTo-Request $text
        if ($asked) { $script:Waiting = $asked }
    }
    if ($script:Waiting -and $S.Finished -and -not $S.Clean -and $UI.CleanPanel.Visibility -ne 'Visible') {
        $next = $script:Waiting; $script:Waiting = $null
        Start-Work $next; return
    }
    foreach ($name in $Rows.Keys) {
        $row = $Rows[$name]; $step = $S.Steps[$name]
        $state = if ($step) { $step.State } else { 'pending' }
        $row.Detail.Text = if ($step) { $step.Detail } else { $T.waiting }
        $row.Title.Foreground = if ($state -eq 'pending') { $Brush.Muted } else { $Brush.Text }
        $row.Detail.Foreground = if ($state -eq 'failed') { $Brush.Bad } else { $Brush.Muted }
        $row.Ring.Stroke = switch ($state) { 'running' { $Brush.Accent } 'done' { $Brush.Ok } 'failed' { $Brush.Bad } default { $Brush.Dim } }
        $row.Ring.Fill = switch ($state) { 'done' { $Brush.Ok } 'failed' { $Brush.Bad } default { $Brush.None } }
        $row.Dot.Fill = $Brush.Accent
        $row.Dot.Visibility = if ($state -eq 'running') { 'Visible' } else { 'Collapsed' }
        $row.Dot.Opacity = 0.45 + 0.55 * [math]::Abs([math]::Sin($script:Tick / 4.0))   # a slow pulse while it works
        $row.Check.Visibility = if ($state -eq 'done') { 'Visible' } else { 'Collapsed' }
        $row.Cross.Visibility = if ($state -eq 'failed') { 'Visible' } else { 'Collapsed' }
        $row.Dash.Visibility = if ($state -eq 'skipped') { 'Visible' } else { 'Collapsed' }
    }

    if ($S.Ask -eq 'network') {
        # The player reads what would change before anything asks for administrator rights
        $S.Ask = $null
        $plan = $S.NetworkPlan
        $lines = @($T.net_plan_card -f $plan.LanName)
        if ($plan.Static) { $lines += $T.net_plan_dhcp -f $plan.Static }
        $lines += $T.net_plan_metric
        $lines += $T.net_plan_other
        $lines += $T.net_plan_share
        $UI.NetLines.Text = ($lines | ForEach-Object { [char]0x2022 + ' ' + $_ }) -join "`n"
        # One box per other card, ticked: the player unticks the ones to keep (a second screen's dock, a VPN for work)
        $UI.NetCards.Children.Clear()
        foreach ($card in @($plan.Others)) {
            $label = New-Object Windows.Controls.TextBlock; $label.TextWrapping = 'Wrap'
            # a virtual card left on makes some games give the other players an address they cannot reach
            $label.Text = if ($card.Virtual) { "$($card.Label) - $($T.net_card_virtual)" } else { $card.Label }
            $box = New-Object Windows.Controls.CheckBox; $box.Style = $Window.FindResource('Chk')
            $box.Content = $label; $box.Tag = $card.Name; $box.IsChecked = $card.Name -notin $S.NetworkKeep
            [void]$UI.NetCards.Children.Add($box)
        }
        $UI.NetCardsBlock.Visibility = if (@($plan.Others).Count) { 'Visible' } else { 'Collapsed' }
        $UI.NetPanel.Visibility = 'Visible'
        if ($CapturePanel) { Save-Picture $CapturePanel; Send-NetworkAnswer 'apply' }
    }
    # The bar: a share when the work knows it, a sliding block while it only knows it is busy
    $width = $UI.Track.ActualWidth
    if ($S.Finished -and -not $S.Clean) { $UI.Fill.Margin = '0'; $UI.Fill.Width = if ($S.Finished -eq 'ok') { $width } else { 0 }; $UI.Fill.Background = $Brush.Ok }
    elseif ($S.Progress -ge 0 -and -not $S.Clean) { $UI.Fill.Margin = '0'; $UI.Fill.Width = $width * $S.Progress / 100; $UI.Fill.Background = $Brush.Accent }
    else {
        $block = $width * 0.28; $x = ($width - $block) * (0.5 + 0.5 * [math]::Sin($script:Tick / 6.0))
        $UI.Fill.Width = $block; $UI.Fill.Margin = "$([int]$x),0,0,0"; $UI.Fill.Background = $Brush.Accent
    }

    if ($S.Ask -eq 'confirm') { $S.Ask = $null; Show-RequestPanel }

    if ($S.Ask -eq 'folder') {
        $S.Ask = $null
        $best = [IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -eq 'Fixed' -and $_.IsReady } | Sort-Object AvailableFreeSpace -Descending | Select-Object -First 1
        $root = $best.RootDirectory.FullName
        $picked = Select-Folder $T.folder_question $root (New-Object Windows.Interop.WindowInteropHelper $Window).Handle
        # No answer, or the disk itself: a folder of its own on the disk with the most room
        $S.GamesDir = if ($picked -and $picked.TrimEnd('\') -ne $root.TrimEnd('\')) { $picked } else { Join-Path $root $T.games_folder }
    }

    # The zips the player already has: offered while games are still to be installed
    $UI.ZipsPanel.Visibility = if (-not $S.Finished -and -not $S.Clean -and $script:LastRequest.Kind -ne 'free-space') { 'Visible' } else { 'Collapsed' }
    $text = if ($S.ZipsDir) { $T.zips_chosen -f $S.ZipsDir } else { $T.zips_offer }
    if ($UI.ZipsText.Text -ne $text) { $UI.ZipsText.Text = $text }

    # What the administrator part did is on offer as soon as it has said something
    $log = @($S.NetworkLog)
    $UI.Details.Visibility = if ($log.Count) { 'Visible' } else { 'Collapsed' }
    if (-not $log.Count) { $UI.DetailsPanel.Visibility = 'Collapsed'; $UI.Details.Content = $T.btn_details }
    elseif ($UI.DetailsPanel.Visibility -eq 'Visible') {
        $text = ($log | ForEach-Object { [char]0x2022 + ' ' + $_ }) -join "`n"
        if ($S.Simulation) { $text = $T.details_simulation + "`n" + $text }
        if ($UI.DetailsText.Text -ne $text) { $UI.DetailsText.Text = $text }
    }

    # The cleaning after the LAN: where it is, then how it ended
    if ($S.Clean) {
        if (-not $S.CleanResult) { if ($S.CleanState) { $UI.Footer.Text = $S.CleanState } }
        else {
            $UI.Footer.Text = if ($S.CleanResult -eq 'ok') { $T.clean_done } else { $T.clean_failed -f $S.CleanResult }
            $S.Clean = $null
        }
    }

    # The player's agreement, asked on their page: the word both sides show, spaced out to be read at a glance
    $approval = $S.Approval
    if ($approval -and -not $S.Finished) { $UI.ApproveWord.Text = ($approval.Word.ToCharArray() -join ' ') }
    $UI.ApprovePanel.Visibility = if ($approval -and -not $S.Finished) { 'Visible' } else { 'Collapsed' }

    if ($S.Finished) {
        $busy = [bool]$S.Clean
        $hasLauncher = Test-Path -LiteralPath (Join-Path $LauncherDir 'LANCommander.Launcher.exe')
        $UI.Open.Visibility = if ($S.Finished -eq 'ok' -and $hasLauncher -and -not $busy) { 'Visible' } else { 'Collapsed' }
        $UI.Retry.Visibility = if ($S.Finished -eq 'failed' -and -not $busy) { 'Visible' } else { 'Collapsed' }
        # Once the work is over, the cleaning is on offer whenever something of the LAN is left on this PC
        $left = $hasLauncher -or @($S.InstalledGames).Count -or ($S.ScriptFile -and (Test-Path -LiteralPath $S.StateFile))
        $UI.Clean.Visibility = if ($left -and -not $busy -and $UI.CleanPanel.Visibility -ne 'Visible') { 'Visible' } else { 'Collapsed' }
        # Room to free whenever games of the launcher, or copies kept for the LAN, are on this PC
        $UI.FreeSpace.Visibility = if ((@($S.InstalledGames).Count -or $script:CopyCount) -and -not $busy -and $UI.CleanPanel.Visibility -ne 'Visible') { 'Visible' } else { 'Collapsed' }
        # The games of their tournaments the player removed: offered, never installed by themselves
        $offered = @($S.Offered)
        if ($offered.Count) { $UI.OfferText.Text = $T.offer_text -f (@($offered | ForEach-Object { $_.name }) -join ', ') }
        $UI.OfferPanel.Visibility = if ($offered.Count -and -not $busy) { 'Visible' } else { 'Collapsed' }
        if ($Cleanup -and $script:CleanupAsked -lt 2) {
            $script:CleanupAsked++
            if ($script:CleanupAsked -eq 1) {
                Show-CleanPanel
                foreach ($box in $UI.CleanChoices.Children) { $box.IsChecked = "$($box.Tag)" -in ($Cleanup -split '\|') }
            } else {   # one tick later, so that the picture shows the window as the player sees it
                if ($Capture) { Save-Picture "$Capture.cleanup.png" }
                Start-Clean
            }
            return
        }
        if ($busy) { return }
        if ($Capture -and -not $script:Captured) {
            if ($ShowDetails -and $log.Count -and $UI.DetailsPanel.Visibility -ne 'Visible') {
                $UI.Details.RaiseEvent((New-Object Windows.RoutedEventArgs ([Windows.Controls.Button]::ClickEvent)))
                return   # the next tick fills the detail, then takes the picture
            }
            $script:Captured = $true
            Save-Picture $Capture
            if ($S.NetworkLog) { [IO.File]::WriteAllLines("$Capture.network.txt", [string[]]@($S.NetworkLog)) }
            $script:CloseOk = $true; $Window.Close()
        }
    }
}

$script:Runner = $null
$script:LastRequest = $null
function Start-Work($Request) {
    $S.Request = $Request; $script:LastRequest = $Request; $S.Confirm = $null; $S.Offered = @()
    $UI.ReqPanel.Visibility = 'Collapsed'; $UI.OfferPanel.Visibility = 'Collapsed'; $UI.FreeSpace.Visibility = 'Collapsed'
    $S.Steps.Clear(); $S.Progress = -1; $S.Finished = $null; $S.Approval = $null
    $S.NetworkAnswer = $S.NetworkPreset; $S.NetworkRequests = 0; $S.NetworkLog = @(); $S.NetworkDisable = $null
    $UI.Retry.Visibility = 'Collapsed'; $UI.Open.Visibility = 'Collapsed'; $UI.ApprovePanel.Visibility = 'Collapsed'
    $UI.NetPanel.Visibility = 'Collapsed'; $UI.Clean.Visibility = 'Collapsed'; $UI.CleanPanel.Visibility = 'Collapsed'
    $S.Clean = $null; $UI.Footer.Text = $T.footer
    if ($script:Runner) { $script:Runner.Dispose() }
    $script:Runner = [powershell]::Create().AddScript($Work).AddArgument($S)
    [void]$script:Runner.BeginInvoke()
}

$UI.Close.Add_Click({ $Window.Close() })
$UI.NetApply.Add_Click({ Invoke-Safely 'apply' { Send-NetworkAnswer 'apply' } })
$UI.NetSkip.Add_Click({ Invoke-Safely 'skip' { Send-NetworkAnswer 'skip' } })
$UI.Details.Add_Click({
    Invoke-Safely 'details' {
        $open = $UI.DetailsPanel.Visibility -ne 'Visible'
        $UI.DetailsPanel.Visibility = if ($open) { 'Visible' } else { 'Collapsed' }
        $UI.Details.Content = if ($open) { $T.btn_details_hide } else { $T.btn_details }
    }
})
$UI.Clean.Add_Click({ Invoke-Safely 'clean panel' { Show-CleanPanel } })
$UI.OpenPage.Add_Click({ Invoke-Safely 'page' { if ($S.Approval -and -not $S.PageFile) { Start-Process $S.Approval.Url } } })
$UI.CleanCancel.Add_Click({ $UI.CleanPanel.Visibility = 'Collapsed' })
$UI.CleanGo.Add_Click({ Invoke-Safely 'clean' { Start-Clean } })
$UI.Retry.Add_Click({
    Invoke-Safely 'retry' { Start-Work $script:LastRequest }
})
$UI.ReqGo.Add_Click({ Invoke-Safely 'request yes' { Send-RequestAnswer $true } })
$UI.ReqCancel.Add_Click({ Invoke-Safely 'request no' { Send-RequestAnswer $false } })
$UI.FreeSpace.Add_Click({ Invoke-Safely 'free space' { Start-Work @{ Kind = 'free-space' } } })
$UI.ZipsGo.Content = $T.btn_zips
$UI.ZipsGo.Add_Click({
    Invoke-Safely 'zips' {
        $start = if ($S.ZipsDir) { $S.ZipsDir } else { [Environment]::GetFolderPath('UserProfile') }
        $picked = Select-Folder $T.zips_question $start (New-Object Windows.Interop.WindowInteropHelper $Window).Handle
        if ($picked) { $S.ZipsDir = $picked }
    }
})
$UI.ShareBox.Add_Click({ Invoke-Safely 'share' { Switch-Sharing ([bool]$UI.ShareBox.IsChecked) } })
$UI.OfferGo.Add_Click({
    Invoke-Safely 'offer' { Start-Work @{ Kind = 'install'; Ids = @($S.Offered | ForEach-Object { "$($_.id)".ToLower() }); Confirmed = $true } }
})
$UI.Open.Add_Click({
    Invoke-Safely 'open' {
        Start-Process -FilePath (Join-Path $LauncherDir 'LANCommander.Launcher.exe') -WorkingDirectory $LauncherDir
        # While this PC shares its games, the window steps aside instead of closing (closing would stop the sharing)
        if ([AlanbixPilote.Relay]::ShareUrl -and $script:CopyCount) { $Window.WindowState = 'Minimized' } else { $Window.Close() }
    }
})

$Timer = New-Object Windows.Threading.DispatcherTimer
$Timer.Interval = [TimeSpan]::FromMilliseconds(120)
$Timer.Add_Tick({ Invoke-Safely 'refresh' { Update-Window } })
$Window.Add_ContentRendered({
    if (-not $KeepConsole) {
        # The console that started this script has nothing to show: the window does the talking
        try {
            Add-Type -Namespace AlanbixPilote -Name Console -MemberDefinition '[DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow(); [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);'
            [void][AlanbixPilote.Console]::ShowWindow([AlanbixPilote.Console]::GetConsoleWindow(), 0)
        } catch {}
    }
    $Timer.Start(); Invoke-Safely 'start' { Start-Work $Request }
})
# Closing stops the sharing: said first, in the window, with Minimise as the answer by default. Said once: a second
# close goes through (a logoff that asks politely is never held back), and so does a window that shares nothing
$script:CloseOk = $false
$Window.Add_Closing({
    param($Win, $Closing)
    try {
        if ($script:CloseOk -or $UI.ClosePanel.Visibility -eq 'Visible' -or -not [AlanbixPilote.Relay]::ShareUrl -or -not $script:CopyCount) { return }
        $Closing.Cancel = $true
        $UI.CloseText.Text = $T.close_share -f $script:CopyCount
        $UI.ClosePanel.Visibility = 'Visible'; $UI.KeepOpen.Visibility = 'Collapsed'
        $UI.ClosePanel.BringIntoView(); [void]$UI.CloseMin.Focus()
        if ($Window.WindowState -eq 'Minimized') { $Window.WindowState = 'Normal' }
        $Window.Activate()
    } catch {}
})
$UI.CloseMin.Add_Click({ $UI.ClosePanel.Visibility = 'Collapsed'; $Window.WindowState = 'Minimized' })
$UI.CloseGo.Add_Click({ $script:CloseOk = $true; $Window.Close() })
$Window.Add_Closed({
    $Timer.Stop(); if ($script:Runner) { $script:Runner.Dispose() }
    try { [AlanbixPilote.Relay]::Offline() } catch {}   # this PC no longer serves its copies
})
[void]$Window.ShowDialog()
