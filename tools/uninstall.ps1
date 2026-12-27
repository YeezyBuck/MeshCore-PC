<#
.SYNOPSIS
  Odinstalowanie MeshCore PC / MeshCore PC uninstaller. Uruchamiane przez uninstall.bat (kopia w %TEMP%).
  Dane uzytkownika domyslnie ZOSTAJA; usuwa sie je tylko na wyrazne zyczenie.
#>
[CmdletBinding()]
param(
    [string]$InstallDir,
    [switch]$Silent,
    [switch]$RemoveData,
    [ValidateSet('', 'none', 'cloudflare', 'tailscale', 'both')][string]$RemoveRemote = '',   # co zrobic z dostepem zdalnym dodanym przez MeshCore
    [string]$Lang,
    [string]$StateKey = 'MeshCore-PC'
)
$ErrorActionPreference = 'Stop'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
if (-not $Lang) { $Lang = if ((Get-UICulture).TwoLetterISOLanguageName -eq 'pl') { 'pl' } else { 'en' } }
function T([string]$pl, [string]$en) { if ($Lang -eq 'pl') { $pl } else { $en } }
function Ask-YesNo([string]$pl, [string]$en, [bool]$default) {
    if ($Silent) { return $default }
    $hint = if ($Lang -eq 'pl') { if ($default) { '[T/n]' } else { '[t/N]' } } else { if ($default) { '[Y/n]' } else { '[y/N]' } }
    while ($true) {
        $a = (Read-Host ((T $pl $en) + ' ' + $hint)).Trim().ToLower()
        if ($a -eq '') { return $default }
        if ($a -in 't', 'tak', 'y', 'yes') { return $true }
        if ($a -in 'n', 'nie', 'no') { return $false }
    }
}

$RegKey = "HKCU:\Software\$StateKey"
$UninstKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$StateKey"
$reg = $null
try { $reg = Get-ItemProperty $RegKey -ErrorAction Stop } catch {}
if (-not $InstallDir -and $reg) { $InstallDir = $reg.InstallDir }
if (-not $InstallDir -or -not (Test-Path (Join-Path $InstallDir 'server.py'))) { Write-Host (T 'Nie znaleziono instalacji MeshCore PC.' 'No MeshCore PC installation found.') -ForegroundColor Red; exit 1 }
$InstallDir = [IO.Path]::GetFullPath($InstallDir).TrimEnd('\')
$ptr = Join-Path $InstallDir 'datadir.txt'
$dataDir = if (Test-Path $ptr) { [Environment]::ExpandEnvironmentVariables((Get-Content $ptr -Encoding UTF8 | Select-Object -First 1).Trim()) } else { Join-Path $InstallDir 'data' }
$dataInside = ([IO.Path]::GetFullPath($dataDir).TrimEnd('\') + '\').StartsWith($InstallDir + '\', [StringComparison]::OrdinalIgnoreCase)

Write-Host ''
Write-Host ((T 'Odinstalowanie MeshCore PC z: ' 'Uninstalling MeshCore PC from: ') + $InstallDir) -ForegroundColor Cyan
Write-Host ((T 'Dane (ustawienia, baza, kopie): ' 'Data (settings, database, backups): ') + $dataDir)
if (-not (Ask-YesNo 'Odinstalowac program?' 'Uninstall the program?' $true)) { Write-Host (T 'Anulowano.' 'Cancelled.'); exit 2 }
$delData = $false
if (Test-Path $dataDir) {
    if ($RemoveData) { $delData = $true }
    elseif (-not $Silent) { $delData = Ask-YesNo 'Usunac TEZ dane (ustawienia, historie, kopie, klucze)? Tej operacji nie da sie cofnac.' 'Delete the data too (settings, history, backups, keys)? This cannot be undone.' $false }
}
if ($delData -and -not $dataInside) { $delData = Ask-YesNo "Dane sa poza folderem programu ($dataDir). Na pewno je usunac?" "The data is outside the program folder ($dataDir). Really delete it?" $false }

# dostep zdalny dodany przez MeshCore (cloudflared w bin\, Tailscale): zapytaj, co z nim zrobic (przed usunieciem plikow)
function Find-Tailscale {
    $c = Get-Command tailscale -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    foreach ($p in @((Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'), (Join-Path ${env:ProgramFiles(x86)} 'Tailscale\tailscale.exe'))) { if ($p -and (Test-Path $p)) { return $p } }
    return $null
}
function Set-RemoteJson([string]$key, $value) {
    $p = Join-Path $dataDir 'remote.json'
    if (-not (Test-Path $p)) { return }
    try {
        $j = Get-Content $p -Raw -Encoding UTF8 | ConvertFrom-Json
        $j | Add-Member -NotePropertyName $key -NotePropertyValue $value -Force
        [IO.File]::WriteAllText($p, ($j | ConvertTo-Json -Depth 6), (New-Object Text.UTF8Encoding($false)))
    } catch {}
}
$mkTs = Join-Path $dataDir '.installed_by_meshcore.tailscale'
$mkCf = Join-Path $dataDir '.installed_by_meshcore.cloudflared'
$cfExe = Join-Path $InstallDir 'bin\cloudflared.exe'
$rr = $RemoveRemote
if (-not $rr -and -not $Silent -and ((Test-Path $cfExe) -or (Test-Path $mkTs) -or (Test-Path $mkCf))) {
    Write-Host ''
    Write-Host (T 'Dostep zdalny dodany przez MeshCore. Co z nim zrobic?' 'Remote access added by MeshCore. What to do with it?')
    Write-Host (T '  1) zostawic                                     [domyslnie]' '  1) leave it                                     [default]')
    Write-Host (T '  2) usunac cloudflared (i wyczyscic token tunelu)' '  2) remove cloudflared (and clear the tunnel token)')
    Write-Host (T '  3) odlaczyc Tailscale od MeshCore (program Tailscale usune tylko, jesli zainstalowal go nasz instalator)' '  3) disconnect Tailscale from MeshCore (I remove the Tailscale program only if our installer installed it)')
    Write-Host (T '  4) oba' '  4) both')
    $rr = switch ((Read-Host '> [1-4]').Trim()) { '2' { 'cloudflare' } '3' { 'tailscale' } '4' { 'both' } default { 'none' } }
}
if ($rr -in @('cloudflare', 'both')) {
    Set-RemoteJson 'token' ''
    Write-Host (T 'Token tunelu Cloudflare wyczyszczony (cloudflared.exe zniknie razem z folderem programu).' 'Cloudflare tunnel token cleared (cloudflared.exe goes with the program folder).')
}
if ($rr -in @('tailscale', 'both')) {
    Set-RemoteJson 'ts_allow' $false
    $ts = Find-Tailscale
    if ($ts) { & $ts serve --https=443 off 2>$null | Out-Null }
    if ((Test-Path $mkTs) -and $ts -and (Get-Command winget -ErrorAction SilentlyContinue) -and ($Silent -or (Ask-YesNo 'Tailscale zainstalowal instalator MeshCore. Odinstalowac program Tailscale z tego komputera?' 'The MeshCore installer installed Tailscale. Uninstall the Tailscale program from this computer?' $true))) {
        & $ts logout 2>$null | Out-Null
        & winget uninstall --id Tailscale.Tailscale -e
        if (-not (Find-Tailscale)) { Remove-Item $mkTs -Force -ErrorAction SilentlyContinue; Write-Host (T 'Tailscale odinstalowany.' 'Tailscale uninstalled.') -ForegroundColor Green }
        else { Write-Host (T 'Nie udalo sie odinstalowac Tailscale: zrob to w Ustawienia -> Aplikacje.' 'Could not uninstall Tailscale: do it in Settings -> Apps.') -ForegroundColor Yellow }
    } else { Write-Host (T 'Tailscale zostaje na komputerze (albo go tu nie instalowalismy); dostep przez niego w programie wylaczony.' 'Tailscale stays on the computer (or we did not install it here); access through it turned off in the program.') }
}

# zatrzymaj dzialajacy program
foreach ($p in Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^pythonw?\.exe$' -and $_.CommandLine -match 'server\.py' -and ($_.CommandLine -like "*$InstallDir*" -or $_.ExecutablePath -like "$InstallDir\*") }) {
    Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
}
Start-Sleep -Seconds 1

# skroty i rejestr
if ($reg) {
    foreach ($f in $reg.DesktopLink) { if ($f -and (Test-Path $f)) { Remove-Item $f -Force -ErrorAction SilentlyContinue } }
    if ($reg.MenuDir -and (Test-Path $reg.MenuDir)) { Remove-Item $reg.MenuDir -Recurse -Force -ErrorAction SilentlyContinue }
}
Remove-Item $UninstKey -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item $RegKey -Recurse -Force -ErrorAction SilentlyContinue

# pliki
$removed = 0
foreach ($item in Get-ChildItem $InstallDir -Force) {
    if ($item.Name -eq 'data' -and -not $delData) { continue }
    try { Remove-Item $item.FullName -Recurse -Force -ErrorAction Stop; $removed++ } catch { Write-Host ((T 'Nie udalo sie usunac: ' 'Could not remove: ') + $item.FullName) -ForegroundColor Yellow }
}
if ($delData -and -not $dataInside -and (Test-Path $dataDir)) { Remove-Item $dataDir -Recurse -Force -ErrorAction SilentlyContinue }
if ((Test-Path $InstallDir) -and -not (Get-ChildItem $InstallDir -Force -ErrorAction SilentlyContinue)) { Remove-Item $InstallDir -Force -ErrorAction SilentlyContinue }
Write-Host ''
Write-Host (T 'MeshCore PC zostal odinstalowany.' 'MeshCore PC has been uninstalled.') -ForegroundColor Green
if (-not $delData -and (Test-Path $dataDir)) { Write-Host ((T 'Twoje dane zostaly w: ' 'Your data was kept in: ') + $dataDir) }
exit 0
