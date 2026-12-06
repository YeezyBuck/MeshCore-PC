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
