<#
    Alanbix Pilote (Windows) - prepares this PC for a LAN run with Alanbix and LANCommander.

    Alanbix hands this file out with its own address and a one-time code already filled in.
    What it does, in order:
      1. trades the code with Alanbix for the player's LANCommander session and the games of their tournaments;
      2. installs the LANCommander launcher from the LAN's server (in the user's profile, no administrator rights);
      3. signs the launcher in and has it install those games.
    It tells Alanbix where it is, so the player's "Getting ready" page follows along.
    It changes no network or firewall setting.
#>
param(
    [string]$InstallRoot,   # where the launcher goes (default: %LOCALAPPDATA%\LANCommander\Launcher)
    [string]$GamesDir,      # games folder; given, no question is asked
    [switch]$NoShortcut,    # no shortcut on the Desktop
    [string]$Capture,       # tests: saves a picture of the window once the work ends, then closes
    [switch]$KeepConsole    # tests: leaves the console window visible
)

$ErrorActionPreference = 'Stop'
$AlanbixUrl = '__ALANBIX_URL__'
$Code = '__CODE__'
$Lang = '__LANG__'

Add-Type -AssemblyName PresentationFramework, PresentationCore, WindowsBase, System.Windows.Forms
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12

# ------------------------------------------------------------------ texts
$Texts = @{
    fr = @{
        subtitle = 'Prépare ce PC pour la LAN'
        step_pair = 'Connexion à Alanbix'; step_launcher = 'Lanceur de jeux'; step_games = 'Jeux de vos tournois'
        waiting = 'En attente'
        pair_running = 'Échange du code…'; pair_done = 'Connecté : {0}'
        pair_failed_code = 'Ce code n''est plus valable. Demandez-en un nouveau dans Alanbix, page « Ma préparation ».'
        pair_failed_net = 'Alanbix ne répond pas : {0}'
        launcher_download = 'Téléchargement depuis le serveur de la LAN… {0} %'; launcher_extract = 'Installation…'
        launcher_done = 'Installé'; launcher_present = 'Déjà installé'
        games_none = 'Aucun jeu à installer pour l''instant'; games_sync = 'Lecture de votre bibliothèque…'
        game_installing = '{0} ({1} sur {2})…'; games_done = 'Jeux prêts : {0}'
        games_failed = 'Prêts : {0}. En échec : {1}'
        footer = 'Le détail s''affiche aussi dans Alanbix, page « Ma préparation ».'
        btn_open = 'Ouvrir le lanceur'; btn_close = 'Fermer'; btn_retry = 'Réessayer'
        code_label = 'Nouveau code'; folder_question = 'Où installer les jeux de la LAN ? Il faut beaucoup de place.'
        games_folder = 'Jeux LAN'
    }
    en = @{
        subtitle = 'Gets this PC ready for the LAN'
        step_pair = 'Connecting to Alanbix'; step_launcher = 'Game launcher'; step_games = 'Games of your tournaments'
        waiting = 'Waiting'
        pair_running = 'Trading the code…'; pair_done = 'Connected: {0}'
        pair_failed_code = 'This code is no longer valid. Ask for a new one in Alanbix, on the "Getting ready" page.'
        pair_failed_net = 'Alanbix does not answer: {0}'
        launcher_download = 'Downloading from the LAN server… {0} %'; launcher_extract = 'Installing…'
        launcher_done = 'Installed'; launcher_present = 'Already installed'
        games_none = 'No game to install for now'; games_sync = 'Reading your library…'
        game_installing = '{0} ({1} of {2})…'; games_done = 'Games ready: {0}'
        games_failed = 'Ready: {0}. Failed: {1}'
        footer = 'The detail also shows in Alanbix, on the "Getting ready" page.'
        btn_open = 'Open the launcher'; btn_close = 'Close'; btn_retry = 'Try again'
        code_label = 'New code'; folder_question = 'Where should the games of the LAN go? They need a lot of room.'
        games_folder = 'LAN games'
    }
    es = @{
        subtitle = 'Prepara este PC para la LAN'
        step_pair = 'Conexión con Alanbix'; step_launcher = 'Lanzador de juegos'; step_games = 'Juegos de sus torneos'
        waiting = 'En espera'
        pair_running = 'Canjeando el código…'; pair_done = 'Conectado: {0}'
        pair_failed_code = 'Este código ya no es válido. Pida uno nuevo en Alanbix, en la página «Mi preparación».'
        pair_failed_net = 'Alanbix no responde: {0}'
        launcher_download = 'Descargando desde el servidor de la LAN… {0} %'; launcher_extract = 'Instalando…'
        launcher_done = 'Instalado'; launcher_present = 'Ya instalado'
        games_none = 'Ningún juego por instalar de momento'; games_sync = 'Leyendo su biblioteca…'
        game_installing = '{0} ({1} de {2})…'; games_done = 'Juegos listos: {0}'
        games_failed = 'Listos: {0}. Con error: {1}'
        footer = 'El detalle también se muestra en Alanbix, en la página «Mi preparación».'
        btn_open = 'Abrir el lanzador'; btn_close = 'Cerrar'; btn_retry = 'Reintentar'
        code_label = 'Nuevo código'; folder_question = '¿Dónde instalar los juegos de la LAN? Hace falta mucho espacio.'
        games_folder = 'Juegos LAN'
    }
}
if (-not $Texts.ContainsKey($Lang)) { $Lang = (Get-Culture).TwoLetterISOLanguageName }
if (-not $Texts.ContainsKey($Lang)) { $Lang = 'en' }
$T = $Texts[$Lang]

# ------------------------------------------------------------------ what the work shares with the window
$LauncherDir = if ($InstallRoot) { $InstallRoot } else { Join-Path $env:LOCALAPPDATA 'LANCommander\Launcher' }
$S = [hashtable]::Synchronized(@{
    AlanbixUrl = $AlanbixUrl.TrimEnd('/'); Code = $Code; T = $T
    LauncherDir = $LauncherDir; GamesDir = $GamesDir; NoShortcut = [bool]$NoShortcut
    Steps = [hashtable]::Synchronized(@{}); Progress = -1; Finished = $null; NeedCode = $false; Ask = $null; ReportToken = $null
})

# ------------------------------------------------------------------ the work (runs beside the window)
$Work = {
    param($S)
    $ErrorActionPreference = 'Stop'
    $exe = Join-Path $S.LauncherDir 'LANCommander.Launcher.exe'
    $settings = Join-Path $S.LauncherDir 'Data\Settings.yml'

    function Set-Step([string]$Name, [string]$State, [string]$Detail) { $S.Steps[$Name] = @{ State = $State; Detail = $Detail } }
    function Send-Json([string]$Url, $Body) {
        $json = $Body | ConvertTo-Json -Compress
        Invoke-RestMethod -Uri $Url -Method Post -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($json)) -TimeoutSec 60
    }
    # Alanbix shows this on the player's page; a lost report never stops the work
    function Send-Progress([string]$Step, [string]$State, [string]$Detail) {
        if (-not $S.ReportToken) { return }
        try { Send-Json "$($S.AlanbixUrl)/lancommander/progress" @{ token = $S.ReportToken; step = $Step; state = $State; detail = $Detail } | Out-Null } catch {}
    }
    function Invoke-Launcher([string[]]$Arguments) {
        $log = Join-Path $env:TEMP ('AlanbixPilote-' + [guid]::NewGuid().ToString('N'))
        Start-Process -FilePath $exe -ArgumentList $Arguments -WorkingDirectory $S.LauncherDir -WindowStyle Hidden `
            -RedirectStandardOutput "$log.out" -RedirectStandardError "$log.err" -Wait | Out-Null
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
    # Signs the launcher in: the session goes into its settings, so the player types no password
    function Set-LauncherSession($Setup) {
        $expires = ([datetime]::Parse("$($Setup.token.expiration)", [Globalization.CultureInfo]::InvariantCulture,
            [Globalization.DateTimeStyles]'AdjustToUniversal, AssumeUniversal')).ToString('yyyy-MM-ddTHH:mm:ss.fffffffZ')
        $auth = @('Authentication:', "  ServerAddress: $($Setup.server_url)/", '  Token:',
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
        } else {
            $lines.AddRange([string[]]$auth)
            $lines.AddRange([string[]]@('Games:', '  InstallDirectories:', "  - '$($S.GamesDir.Replace("'", "''"))'"))
        }
        New-Item -ItemType Directory -Force -Path (Split-Path $settings) | Out-Null
        [IO.File]::WriteAllLines($settings, $lines, (New-Object Text.UTF8Encoding $false))
    }

    # ---- 1. the code against the player's session
    Set-Step 'pair' 'running' $S.T.pair_running
    try { $setup = Send-Json "$($S.AlanbixUrl)/lancommander/setup" @{ code = $S.Code } }
    catch {
        $status = 0; try { $status = [int]$_.Exception.Response.StatusCode } catch {}
        if ($status -eq 404 -or $status -eq 429) { Set-Step 'pair' 'failed' $S.T.pair_failed_code; $S.NeedCode = $true }
        else { Set-Step 'pair' 'failed' ($S.T.pair_failed_net -f $_.Exception.Message) }
        $S.Finished = 'failed'; return
    }
    $S.ReportToken = $setup.report_token
    Set-Step 'pair' 'done' ($S.T.pair_done -f $setup.username)

    # ---- 2. the launcher, from the LAN's own server
    try {
        Get-Process 'LANCommander.Launcher' -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path -like "$($S.LauncherDir)*" } |
            ForEach-Object { [void]$_.CloseMainWindow(); if (-not $_.WaitForExit(5000)) { $_.Kill() } }   # its settings and library are about to change
        if (Test-Path -LiteralPath $exe) { Set-Step 'launcher' 'done' $S.T.launcher_present }
        else {
            Set-Step 'launcher' 'running' ($S.T.launcher_download -f 0); Send-Progress 'launcher' 'running' ''
            $zip = Join-Path $env:TEMP 'AlanbixPilote-launcher.zip'
            $request = [Net.HttpWebRequest]::Create("$($setup.server_url)/api/Launcher/Download?platform=Windows&architecture=x64")
            $request.Timeout = 30000; $request.ReadWriteTimeout = 60000
            $response = $request.GetResponse(); $total = $response.ContentLength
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
        if (-not (Test-Path -LiteralPath $settings) -and -not $S.GamesDir) {
            $S.Ask = 'folder'   # the window asks; the work waits for the answer
            while (-not $S.GamesDir) { Start-Sleep -Milliseconds 200 }
        }
        Set-LauncherSession $setup
        if (-not $S.NoShortcut) {
            $shortcut = (New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'LANCommander.lnk'))
            $shortcut.TargetPath = $exe; $shortcut.WorkingDirectory = $S.LauncherDir; $shortcut.Save()
        }
        Send-Progress 'launcher' 'done' ''
    } catch {
        Set-Step 'launcher' 'failed' $_.Exception.Message; Send-Progress 'launcher' 'failed' $_.Exception.Message
        $S.Progress = -1; $S.Finished = 'failed'; return
    }

    # ---- 3. the games of the player's tournaments
    $games = @($setup.games)
    if ($games.Count -eq 0) { Set-Step 'games' 'done' $S.T.games_none; Send-Progress 'games' 'done' ''; $S.Finished = 'ok'; return }
    try {
        Set-Step 'games' 'running' $S.T.games_sync; Send-Progress 'games' 'running' ''
        [void](Invoke-Launcher @('Sync'))
        $ready = 0; $failed = @(); $i = 0
        foreach ($game in $games) {
            $i++; $S.Progress = [int](100 * ($i - 1) / $games.Count)
            Set-Step 'games' 'running' ($S.T.game_installing -f $game.name, $i, $games.Count)
            Send-Progress 'games' 'running' "$($game.name) ($i/$($games.Count))"
            if (Test-GameInstalled $game.id) { $ready++; continue }
            [void](Invoke-Launcher @('Install', '--GameId', $game.id))
            if (Test-GameInstalled $game.id) { $ready++ } else { $failed += $game.name }
        }
        $S.Progress = -1
        if ($failed.Count) {
            $detail = $S.T.games_failed -f $ready, ($failed -join ', ')
            Set-Step 'games' 'failed' $detail; Send-Progress 'games' 'failed' ($failed -join ', '); $S.Finished = 'failed'
        } else {
            Set-Step 'games' 'done' ($S.T.games_done -f $ready); Send-Progress 'games' 'done' ''; $S.Finished = 'ok'
        }
    } catch {
        Set-Step 'games' 'failed' $_.Exception.Message; Send-Progress 'games' 'failed' $_.Exception.Message
        $S.Progress = -1; $S.Finished = 'failed'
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
  </Window.Resources>
  <Border x:Name="Root" Background="#0E1220" Padding="26,24,26,22">
    <StackPanel>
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
      <StackPanel x:Name="CodePanel" Visibility="Collapsed" Margin="0,16,0,0">
        <TextBlock x:Name="CodeLabel" Foreground="#8D95AE" FontSize="12" Margin="2,0,0,5"/>
        <TextBox x:Name="CodeBox" FontFamily="Consolas" FontSize="20" FontWeight="Bold" CharacterCasing="Upper" MaxLength="9" Padding="10,7"
                 Background="#161B2C" Foreground="#F3F5FB" BorderBrush="#5B7CFF" CaretBrush="#F3F5FB" HorizontalContentAlignment="Center"/>
      </StackPanel>
      <TextBlock x:Name="Footer" TextWrapping="Wrap" Foreground="#8D95AE" FontSize="12" Margin="2,14,0,0"/>
      <StackPanel Orientation="Horizontal" HorizontalAlignment="Right" Margin="0,18,0,0">
        <Button x:Name="Retry" Style="{StaticResource Btn}" Visibility="Collapsed"/>
        <Button x:Name="Open" Style="{StaticResource Btn}" Visibility="Collapsed" Background="#4C6FFF" BorderBrush="#4C6FFF" Foreground="White"/>
        <Button x:Name="Close" Style="{StaticResource Btn}"/>
      </StackPanel>
    </StackPanel>
  </Border>
</Window>
'@
$Window = [Windows.Markup.XamlReader]::Load((New-Object Xml.XmlNodeReader $Xaml))
$UI = @{}
foreach ($name in 'Root', 'Subtitle', 'Steps', 'Track', 'Fill', 'CodePanel', 'CodeLabel', 'CodeBox', 'Footer', 'Retry', 'Open', 'Close') { $UI[$name] = $Window.FindName($name) }
$UI.Subtitle.Text = $T.subtitle; $UI.Footer.Text = $T.footer; $UI.CodeLabel.Text = $T.code_label
$UI.Retry.Content = $T.btn_retry; $UI.Open.Content = $T.btn_open; $UI.Close.Content = $T.btn_close

function New-Brush([string]$Hex) { New-Object Windows.Media.SolidColorBrush ([Windows.Media.ColorConverter]::ConvertFromString($Hex)) }
$Brush = @{ Dim = New-Brush '#3A4262'; Accent = New-Brush '#5B7CFF'; Ok = New-Brush '#10B981'; Bad = New-Brush '#EF4444'
            Text = New-Brush '#F3F5FB'; Muted = New-Brush '#8D95AE'; White = New-Brush '#FFFFFF'; None = [Windows.Media.Brushes]::Transparent }

# One row per step: a round mark, a title, a line of detail
$Rows = [ordered]@{}
foreach ($name in 'pair', 'launcher', 'games') {
    $grid = New-Object Windows.Controls.Grid; $grid.Margin = '0,10,0,10'
    foreach ($w in 'Auto', '*') { $c = New-Object Windows.Controls.ColumnDefinition; $c.Width = $w; [void]$grid.ColumnDefinitions.Add($c) }
    $mark = New-Object Windows.Controls.Grid; $mark.Width = 24; $mark.Height = 24; $mark.VerticalAlignment = 'Top'; $mark.Margin = '0,1,13,0'
    $ring = New-Object Windows.Shapes.Ellipse; $ring.StrokeThickness = 2
    $dot = New-Object Windows.Shapes.Ellipse; $dot.Width = 8; $dot.Height = 8
    $check = New-Object Windows.Shapes.Path; $check.Data = [Windows.Media.Geometry]::Parse('M6.5,12.5 L10.5,16.5 L17.5,8.5')
    $check.Stroke = $Brush.White; $check.StrokeThickness = 2.3; $check.StrokeStartLineCap = 'Round'; $check.StrokeEndLineCap = 'Round'; $check.StrokeLineJoin = 'Round'
    $cross = New-Object Windows.Shapes.Path; $cross.Data = [Windows.Media.Geometry]::Parse('M8.5,8.5 L15.5,15.5 M15.5,8.5 L8.5,15.5')
    $cross.Stroke = $Brush.White; $cross.StrokeThickness = 2.3; $cross.StrokeStartLineCap = 'Round'; $cross.StrokeEndLineCap = 'Round'
    foreach ($shape in $ring, $dot, $check, $cross) { [void]$mark.Children.Add($shape) }
    $text = New-Object Windows.Controls.StackPanel; [Windows.Controls.Grid]::SetColumn($text, 1)
    $title = New-Object Windows.Controls.TextBlock; $title.Text = $T["step_$name"]; $title.FontSize = 14; $title.FontWeight = 'SemiBold'
    $detail = New-Object Windows.Controls.TextBlock; $detail.FontSize = 12.5; $detail.TextWrapping = 'Wrap'; $detail.Margin = '0,2,0,0'
    [void]$text.Children.Add($title); [void]$text.Children.Add($detail)
    [void]$grid.Children.Add($mark); [void]$grid.Children.Add($text); [void]$UI.Steps.Children.Add($grid)
    $Rows[$name] = @{ Ring = $ring; Dot = $dot; Check = $check; Cross = $cross; Title = $title; Detail = $detail }
}

$script:Tick = 0
function Update-Window {
    $script:Tick++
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
    }
    # The bar: a share when the work knows it, a sliding block while it only knows it is busy
    $width = $UI.Track.ActualWidth
    if ($S.Finished) { $UI.Fill.Margin = '0'; $UI.Fill.Width = if ($S.Finished -eq 'ok') { $width } else { 0 }; $UI.Fill.Background = $Brush.Ok }
    elseif ($S.Progress -ge 0) { $UI.Fill.Margin = '0'; $UI.Fill.Width = $width * $S.Progress / 100; $UI.Fill.Background = $Brush.Accent }
    else {
        $block = $width * 0.28; $x = ($width - $block) * (0.5 + 0.5 * [math]::Sin($script:Tick / 6.0))
        $UI.Fill.Width = $block; $UI.Fill.Margin = "$([int]$x),0,0,0"; $UI.Fill.Background = $Brush.Accent
    }

    if ($S.Ask -eq 'folder') {
        $S.Ask = $null
        $best = [IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -eq 'Fixed' -and $_.IsReady } | Sort-Object AvailableFreeSpace -Descending | Select-Object -First 1
        $default = Join-Path $best.RootDirectory.FullName $T.games_folder
        $dialog = New-Object Windows.Forms.FolderBrowserDialog
        $dialog.Description = $T.folder_question; $dialog.ShowNewFolderButton = $true; $dialog.SelectedPath = $best.RootDirectory.FullName
        $S.GamesDir = if ($dialog.ShowDialog() -eq 'OK' -and $dialog.SelectedPath -ne $best.RootDirectory.FullName) { $dialog.SelectedPath } else { $default }
    }

    if ($S.Finished) {
        $UI.Open.Visibility = if ($S.Finished -eq 'ok') { 'Visible' } else { 'Collapsed' }
        $UI.Retry.Visibility = if ($S.Finished -eq 'failed') { 'Visible' } else { 'Collapsed' }
        $UI.CodePanel.Visibility = if ($S.NeedCode) { 'Visible' } else { 'Collapsed' }
        if ($Capture -and -not $script:Captured) {
            $script:Captured = $true
            $Window.UpdateLayout()
            $picture = New-Object Windows.Media.Imaging.RenderTargetBitmap ([int]$UI.Root.ActualWidth), ([int]$UI.Root.ActualHeight), 96, 96, ([Windows.Media.PixelFormats]::Pbgra32)
            $picture.Render($UI.Root)
            $png = New-Object Windows.Media.Imaging.PngBitmapEncoder; [void]$png.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($picture))
            $file = [IO.File]::Create($Capture); try { $png.Save($file) } finally { $file.Dispose() }
            $Window.Close()
        }
    }
}

$script:Runner = $null
function Start-Work {
    $S.Steps.Clear(); $S.Progress = -1; $S.Finished = $null; $S.NeedCode = $false
    $UI.Retry.Visibility = 'Collapsed'; $UI.Open.Visibility = 'Collapsed'; $UI.CodePanel.Visibility = 'Collapsed'
    if ($script:Runner) { $script:Runner.Dispose() }
    $script:Runner = [powershell]::Create().AddScript($Work).AddArgument($S)
    [void]$script:Runner.BeginInvoke()
}

$UI.Close.Add_Click({ $Window.Close() })
$UI.Retry.Add_Click({
    if ($S.NeedCode) { if (-not $UI.CodeBox.Text.Trim()) { $UI.CodeBox.Focus(); return }; $S.Code = $UI.CodeBox.Text.Trim() }
    Start-Work
})
$UI.Open.Add_Click({
    Start-Process -FilePath (Join-Path $LauncherDir 'LANCommander.Launcher.exe') -WorkingDirectory $LauncherDir
    $Window.Close()
})

$Timer = New-Object Windows.Threading.DispatcherTimer
$Timer.Interval = [TimeSpan]::FromMilliseconds(120)
$Timer.Add_Tick({ Update-Window })
$Window.Add_ContentRendered({
    if (-not $KeepConsole) {
        # The console that started this script has nothing to show: the window does the talking
        try {
            Add-Type -Namespace AlanbixPilote -Name Console -MemberDefinition '[DllImport("kernel32.dll")] public static extern IntPtr GetConsoleWindow(); [DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr h, int c);'
            [void][AlanbixPilote.Console]::ShowWindow([AlanbixPilote.Console]::GetConsoleWindow(), 0)
        } catch {}
    }
    $Timer.Start(); Start-Work
})
$Window.Add_Closed({ $Timer.Stop(); if ($script:Runner) { $script:Runner.Dispose() } })
[void]$Window.ShowDialog()
