<#
.SYNOPSIS
  Instalator MeshCore PC dla Windows / MeshCore PC installer for Windows.

.DESCRIPTION
  - sprawdza Pythona 3.11+ (64-bit) i, za zgoda, instaluje go (winget albo oficjalny instalator python.org)
  - pozwala wybrac folder instalacji; wykrywa wczesniejsza instalacje i ja aktualizuje
  - uzywa danych wczesniejszej instalacji (w miejscu albo kopiujac) albo tworzy nowe
  - przy aktualizacji sprawdza, czy baza i konfiguracja wymagaja zmian, robi kopie i je wykonuje
  - tworzy srodowisko Python z zaleznosciami, skroty i wpis w "Aplikacje i funkcje" (bez praw administratora)

  Uruchomienie: dwukrotne klikniecie install.bat albo
    powershell -ExecutionPolicy Bypass -File tools\install.ps1 [-InstallDir C:\MeshCore] [-Silent]

.PARAMETER InstallDir          folder instalacji (domyslnie wczesniejsza instalacja albo %LOCALAPPDATA%\Programs\MeshCore-PC)
.PARAMETER DataDir             folder danych (domyslnie <instalacja>\data)
.PARAMETER ReuseData           co zrobic ze znalezionymi wczesniejszymi danymi: inplace (uzywaj w miejscu), copy (skopiuj), new (zacznij od zera)
.PARAMETER PythonExe           wskazany python.exe (pomija wyszukiwanie)
.PARAMETER Silent              bez pytan (przyjmuje wartosci domyslne)
.PARAMETER NoShortcuts         bez skrotow
.PARAMETER DesktopShortcut     skrot takze na pulpicie
.PARAMETER InstallCloudflared  to samo co -Remote cloudflare (pobierz cloudflared)
.PARAMETER RemoteOnly          tylko dodaj dostep zdalny wskazany w -Remote do istniejacej instalacji (bez Pythona, bibliotek i kopiowania plikow)
.PARAMETER RemoveRemote        usun dodatek dostepu zdalnego: cloudflare, tailscale albo both (Tailscale jako program tylko, jesli zainstalowal go ten instalator)
.PARAMETER Remote              dostep spoza sieci domowej: none, cloudflare (tunel), tailscale (prywatna siec) albo both; bez parametru instalator zapyta (-Silent = none)
.PARAMETER NoLaunch            nie uruchamiaj programu po instalacji
.PARAMETER DryRun              nie instaluj Pythona ani cloudflared, tylko pokaz, co by zrobiono
.PARAMETER Lang                pl albo en (domyslnie wg jezyka Windows)
#>
[CmdletBinding()]
param(
    [string]$InstallDir,
    [string]$DataDir,
    [ValidateSet('', 'inplace', 'copy', 'new')][string]$ReuseData = '',
    [string]$PythonExe,
    [switch]$Silent,
    [switch]$NoShortcuts,
    [switch]$DesktopShortcut,
    [switch]$InstallCloudflared,
    [ValidateSet('', 'none', 'cloudflare', 'tailscale', 'both')][string]$Remote = '',
    [switch]$RemoteOnly,
    [ValidateSet('', 'none', 'cloudflare', 'tailscale', 'both')][string]$RemoveRemote = '',
    [switch]$NoLaunch,
    [switch]$DryRun,
    [string]$Lang,
    [string]$StateKey = 'MeshCore-PC',          # nazwa kluczy w rejestrze (testy uzywaja innej)
    [switch]$IgnoreInstalledPython              # tylko testy: udawaj, ze nie ma Pythona
)

$ErrorActionPreference = 'Stop'
[Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}

$Src = Split-Path -Parent $PSScriptRoot
$Version = (Get-Content (Join-Path $Src 'VERSION') -ErrorAction SilentlyContinue | Select-Object -First 1)
if (-not $Version) { $Version = '0' }
$Version = "$Version".Trim()
if (-not $Lang) { $Lang = if ((Get-UICulture).TwoLetterISOLanguageName -eq 'pl') { 'pl' } else { 'en' } }
$RegKey = "HKCU:\Software\$StateKey"
$UninstKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\$StateKey"
$PyVersion = '3.12.10'
$PyUrl = "https://www.python.org/ftp/python/$PyVersion/python-$PyVersion-amd64.exe"
$PySha256 = '67B5635E80EA51072B87941312D00EC8927C4DB9BA18938F7AD2D27B328B95FB'   # sprawdzone: podpis PSF jest prawidlowy
$Work = Join-Path $env:TEMP 'MeshCorePC-setup'
$Log = Join-Path $env:TEMP ("MeshCorePC-install-{0}.log" -f (Get-Date -Format 'yyyyMMdd-HHmmss'))

function T([string]$pl, [string]$en) { if ($Lang -eq 'pl') { $pl } else { $en } }
function Say([string]$text, [string]$color = '') {
    if ($color) { Write-Host $text -ForegroundColor $color } else { Write-Host $text }
    Add-Content -Path $Log -Value $text -ErrorAction SilentlyContinue
}
function Step([string]$text) { Say ''; Say ('== ' + $text) 'Cyan' }
function Fail([string]$text, [int]$code = 1) {
    Say ((T 'BLAD: ' 'ERROR: ') + $text) 'Red'
    if ($script:Rb -and $script:Rb.Armed) { Restore-Program }
    Say ((T 'Dziennik instalacji: ' 'Install log: ') + $Log)
    exit $code
}

function Ask-YesNo([string]$pl, [string]$en, [bool]$default = $true) {
    if ($Silent) { return $default }
    $hint = if ($Lang -eq 'pl') { if ($default) { '[T/n]' } else { '[t/N]' } } else { if ($default) { '[Y/n]' } else { '[y/N]' } }
    while ($true) {
        $a = (Read-Host ((T $pl $en) + ' ' + $hint)).Trim().ToLower()
        if ($a -eq '') { return $default }
        if ($a -in 't', 'tak', 'y', 'yes') { return $true }
        if ($a -in 'n', 'nie', 'no') { return $false }
    }
}

function Select-Folder([string]$start) {
    try {
        Add-Type -AssemblyName System.Windows.Forms
        $d = New-Object System.Windows.Forms.FolderBrowserDialog
        $d.Description = T 'Wybierz folder instalacji MeshCore PC' 'Choose the MeshCore PC install folder'
        $d.ShowNewFolderButton = $true
        if ($start -and (Test-Path $start)) { $d.SelectedPath = $start }
        if ($d.ShowDialog() -eq [System.Windows.Forms.DialogResult]::OK) { return $d.SelectedPath }
    } catch {}
    return $null
}

function Test-HasData([string]$dir) {
    return [bool]($dir -and ((Test-Path (Join-Path $dir 'mesh.db')) -or (Test-Path (Join-Path $dir 'config.json'))))
}
function Get-DataDirOf([string]$installDir) {   # gdzie dana instalacja trzyma dane
    $f = Join-Path $installDir 'datadir.txt'
    if (Test-Path $f) {
        $line = (Get-Content $f -Encoding UTF8 | Select-Object -First 1)
        if ($line) { return [Environment]::ExpandEnvironmentVariables($line.Trim()) }
    }
    return (Join-Path $installDir 'data')
}
function Same-Path([string]$a, [string]$b) {
    if (-not $a -or -not $b) { return $false }
    return ([IO.Path]::GetFullPath($a).TrimEnd('\') -ieq [IO.Path]::GetFullPath($b).TrimEnd('\'))
}

# ---------------------------------------------------------------- Python
function Test-PythonExe([string]$exe) {
    if (-not $exe -or -not (Test-Path $exe)) { return $null }
    if ($exe -like '*\WindowsApps\*') { return $null }   # skrot Sklepu Microsoft, nie prawdziwy Python
    try {
        $out = & $exe -c "import sys; print(sys.version_info[0], sys.version_info[1], sys.maxsize > 2**32)" 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $out) { return $null }
        $p = "$out".Trim().Split(' ')
        if ([int]$p[0] -eq 3 -and [int]$p[1] -ge 11 -and $p[2] -eq 'True') { return [version]("{0}.{1}" -f $p[0], $p[1]) }
    } catch {}
    return $null
}
function Find-Python {
    $cands = New-Object System.Collections.Generic.List[string]
    if ($PythonExe) { $cands.Add($PythonExe) }
    foreach ($root in 'HKCU:\Software\Python\PythonCore', 'HKLM:\Software\Python\PythonCore', 'HKLM:\Software\WOW6432Node\Python\PythonCore') {
        if (Test-Path $root) {
            foreach ($k in Get-ChildItem $root -ErrorAction SilentlyContinue) {
                try { $e = (Get-ItemProperty (Join-Path $k.PSPath 'InstallPath') -ErrorAction Stop).ExecutablePath; if ($e) { $cands.Add($e) } } catch {}
            }
        }
    }
    foreach ($g in "$env:LOCALAPPDATA\Programs\Python\Python3*\python.exe", "$env:ProgramFiles\Python3*\python.exe") {
        Get-ChildItem $g -ErrorAction SilentlyContinue | ForEach-Object { $cands.Add($_.FullName) }
    }
    $pyl = Get-Command py -ErrorAction SilentlyContinue
    if ($pyl) { try { $o = & $pyl.Source -3 -c "import sys; print(sys.executable)" 2>$null; if ($o) { $cands.Add("$o".Trim()) } } catch {} }
    $pc = Get-Command python -ErrorAction SilentlyContinue
    if ($pc) { $cands.Add($pc.Source) }
    $best = $null; $bestV = $null
    foreach ($c in ($cands | Select-Object -Unique)) {
        $v = Test-PythonExe $c
        if ($v -and (-not $bestV -or $v -gt $bestV)) { $best = $c; $bestV = $v }
    }
    if ($best) { return [pscustomobject]@{ Exe = $best; Version = $bestV } }
    return $null
}
function Install-Python {
    Step (T "Instalacja Pythona $PyVersion (dla biezacego uzytkownika, bez praw administratora)" "Installing Python $PyVersion (current user, no administrator rights)")
    if (-not [Environment]::Is64BitOperatingSystem) { Fail (T 'Wymagany 64-bitowy Windows.' '64-bit Windows is required.') }
    $winget = Get-Command winget -ErrorAction SilentlyContinue
    if ($winget) {
        $args1 = @('install', '-e', '--id', 'Python.Python.3.12', '--scope', 'user', '--silent', '--accept-package-agreements', '--accept-source-agreements')
        Say ('winget ' + ($args1 -join ' '))
        if (-not $DryRun) {
            try { & $winget.Source @args1 | ForEach-Object { Add-Content $Log $_ } } catch { Say ((T 'winget nie powiodl sie: ' 'winget failed: ') + $_.Exception.Message) 'Yellow' }
            $r = Find-Python
            if ($r) { return $r }
        } else { return $null }
    }
    New-Item -ItemType Directory -Force $Work | Out-Null
    $dst = Join-Path $Work "python-$PyVersion-amd64.exe"
    Say ((T 'Pobieram ' 'Downloading ') + $PyUrl)
    if ($DryRun) { Say (T '(DryRun) pobralbym, sprawdzil SHA256 i podpis, i uruchomil instalator /quiet' '(DryRun) would download, verify SHA256 and signature, and run the installer /quiet'); return $null }
    Invoke-WebRequest -Uri $PyUrl -OutFile $dst -UseBasicParsing
    $h = (Get-FileHash $dst -Algorithm SHA256).Hash
    if ($h -ne $PySha256) { Remove-Item $dst -Force; Fail (T "Suma kontrolna instalatora Pythona sie nie zgadza ($h). Przerywam." "Python installer checksum mismatch ($h). Aborting.") }
    $sig = Get-AuthenticodeSignature $dst
    if ($sig.Status -ne 'Valid' -or $sig.SignerCertificate.Subject -notlike '*Python Software Foundation*') { Remove-Item $dst -Force; Fail (T 'Podpis instalatora Pythona jest nieprawidlowy. Przerywam.' 'The Python installer signature is not valid. Aborting.') }
    Say (T 'Suma SHA256 i podpis Python Software Foundation sa prawidlowe. Instaluje...' 'SHA256 and Python Software Foundation signature are valid. Installing...')
    $p = Start-Process -FilePath $dst -ArgumentList '/quiet', 'InstallAllUsers=0', 'PrependPath=0', 'Include_launcher=0', 'Include_test=0', 'Include_doc=0', 'Include_pip=1', 'Shortcuts=0' -Wait -PassThru
    if ($p.ExitCode -ne 0) { Fail (T "Instalator Pythona zakonczyl sie kodem $($p.ExitCode)." "The Python installer exited with code $($p.ExitCode).") }
    return (Find-Python)
}

# ---------------------------------------------------------------- procesy
function Stop-Instances([string]$installDir, [string[]]$dataDirs) {
    # zatrzymujemy tylko proces z TEGO folderu instalacji albo taki, ktory uzywa TYCH SAMYCH danych (inne instancje zostaja)
    $found = @()
    $dirFull = if ($installDir -and (Test-Path $installDir)) { [IO.Path]::GetFullPath($installDir).TrimEnd('\') } else { $null }
    foreach ($p in Get-CimInstance Win32_Process -ErrorAction SilentlyContinue | Where-Object { $_.Name -match '^pythonw?\.exe$' -and $_.CommandLine -match 'server\.py' }) {
        $prog = $null
        if ($p.ExecutablePath -match '^(.*)\\venv\\Scripts\\pythonw?\.exe$') { $prog = $Matches[1] }
        $same = ($dirFull -and (($prog -and (Same-Path $prog $dirFull)) -or "$($p.CommandLine)" -like "*$dirFull*"))
        $sameData = $false
        if ($prog -and (Test-Path (Join-Path $prog 'server.py'))) {
            $pd = Get-DataDirOf $prog
            foreach ($d in $dataDirs) { if ($d -and (Same-Path $pd $d)) { $sameData = $true } }
        }
        if ($same -or $sameData) { $found += $p }
    }
    if (-not $found) { return }
    Say (T 'Dziala MeshCore PC (ten sam folder albo te same dane):' 'MeshCore PC is running (same folder or same data):') 'Yellow'
    $found | ForEach-Object { Say ('  PID {0}: {1}' -f $_.ProcessId, ("$($_.CommandLine)".Substring(0, [Math]::Min(110, "$($_.CommandLine)".Length)))) }
    if (-not (Ask-YesNo 'Zatrzymac go na czas instalacji?' 'Stop it for the installation?' $true)) { Fail (T 'Zamknij program i uruchom instalator ponownie.' 'Close the program and run the installer again.') 2 }
    foreach ($p in $found) { Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue }
    Start-Sleep -Seconds 2
}

# ---------------------------------------------------------------- kopia poprzedniej wersji i cofanie przy bledzie
$ProgFiles = @('server.py', 'remote.py', 'i18n.py', 'migrate.py', 'updater.py', 'requirements.txt', 'VERSION', 'LICENSE', 'README.md', 'README.pl.md', 'SECURITY.md',
               'THIRD_PARTY_NOTICES.md', 'start.bat', 'uninstall.bat', 'selftest.py', 'selftest_remote.py')
$ProgDirs = @('web', 'tools', 'assets')
$script:Rb = $null   # punkt cofania: Dir (kopia programu), Armed, DataBackup, FinalData, VenvOld, PipTouched

function New-ProgramBackup([string]$oldVersion) {
    $root = Join-Path $Target 'upgrade_backup_program'
    $dir = Join-Path $root ((Get-Date -Format 'yyyyMMdd-HHmmss') + '-v' + $(if ($oldVersion) { $oldVersion } else { 'x' }))
    New-Item -ItemType Directory -Force $dir | Out-Null
    foreach ($f in ($ProgFiles + 'datadir.txt')) { $s = Join-Path $Target $f; if (Test-Path $s) { Copy-Item $s (Join-Path $dir $f) -Force } }
    foreach ($d in $ProgDirs) { $s = Join-Path $Target $d; if (Test-Path $s) { Copy-Item $s (Join-Path $dir $d) -Recurse -Force } }
    $vp = Join-Path $Target 'venv\Scripts\python.exe'
    if (Test-Path $vp) { try { & $vp -m pip freeze 2>$null | Set-Content (Join-Path $dir 'pip-freeze.txt') -Encoding ASCII } catch {} }
    Get-ChildItem $root -Directory | Sort-Object Name -Descending | Select-Object -Skip 3 | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue   # zostaja 3 ostatnie
    return $dir
}

function Restore-Program {
    $rb = $script:Rb
    if (-not $rb -or -not $rb.Armed) { return }
    $rb.Armed = $false
    Say ''
    Say (T 'COFAM AKTUALIZACJE: przywracam poprzednia wersje programu...' 'ROLLING BACK: restoring the previous version of the program...') 'Yellow'
    try {
        foreach ($d in $ProgDirs) { $p = Join-Path $Target $d; if (Test-Path $p) { Remove-Item $p -Recurse -Force -ErrorAction SilentlyContinue } }
        foreach ($f in ($ProgFiles + 'datadir.txt')) { $p = Join-Path $Target $f; if (Test-Path $p) { Remove-Item $p -Force -ErrorAction SilentlyContinue } }
        foreach ($f in ($ProgFiles + 'datadir.txt')) { $s = Join-Path $rb.Dir $f; if (Test-Path $s) { Copy-Item $s (Join-Path $Target $f) -Force } }
        foreach ($d in $ProgDirs) { $s = Join-Path $rb.Dir $d; if (Test-Path $s) { Copy-Item $s (Join-Path $Target $d) -Recurse -Force } }
        $venvDir = Join-Path $Target 'venv'
        if (Test-Path "$venvDir.new") { Remove-Item "$venvDir.new" -Recurse -Force -ErrorAction SilentlyContinue }
        if ($rb.VenvOld -and (Test-Path $rb.VenvOld)) {   # srodowisko zostalo podmienione: wracamy do poprzedniego
            if (Test-Path $venvDir) { Remove-Item $venvDir -Recurse -Force -ErrorAction SilentlyContinue }
            Rename-Item -Path $rb.VenvOld -NewName 'venv'
        } elseif ($rb.PipTouched) {   # biblioteki zmieniane w miejscu: przywracamy wersje z kopii
            $fz = Join-Path $rb.Dir 'pip-freeze.txt'; $vp = Join-Path $venvDir 'Scripts\python.exe'
            if ((Test-Path $fz) -and (Test-Path $vp)) {
                Say (T 'Przywracam poprzednie wersje bibliotek (wymaga internetu)...' 'Restoring the previous library versions (needs internet)...')
                try { & $vp -m pip install -q --disable-pip-version-check -r $fz 2>$null | Out-Null } catch { Say (T 'Nie udalo sie przywrocic bibliotek automatycznie: uruchom install.bat ponownie.' 'Could not restore the libraries automatically: run install.bat again.') 'Yellow' }
            }
        }
        if ($rb.DataBackup -and (Test-Path $rb.DataBackup) -and $rb.FinalData) {   # migracja danych juz ruszyla: wracamy do stanu sprzed niej
            foreach ($x in 'mesh.db-wal', 'mesh.db-shm') { $q = Join-Path $rb.FinalData $x; if (Test-Path $q) { Remove-Item $q -Force -ErrorAction SilentlyContinue } }
            foreach ($x in 'mesh.db', 'config.json', 'remote.json') { $q = Join-Path $rb.DataBackup $x; if (Test-Path $q) { Copy-Item $q (Join-Path $rb.FinalData $x) -Force } }
            Say (T 'Dane (baza, konfiguracja) przywrocone z kopii sprzed zmian.' 'Data (database, configuration) restored from the pre-change backup.')
        }
        Say (T 'Przywrocono poprzednia wersje programu. Twoje dane sa nienaruszone.' 'The previous version of the program was restored. Your data is intact.') 'Green'
    } catch {
        Say ((T 'Nie udalo sie w pelni cofnac zmian: ' 'Could not fully roll back: ') + $_.Exception.Message) 'Red'
        Say ((T 'Kopia poprzedniej wersji: ' 'Previous version backup: ') + $rb.Dir) 'Yellow'
    }
}

# ---------------------------------------------------------------- dostep zdalny (Cloudflare i/albo Tailscale)
# Sama instalacja niczego nie otwiera: wlaczenie jest w programie (zakladka Dostep zdalny), a kazde wejscie spoza sieci lokalnej wymaga hasla.
# Znaczniki <dane>\.installed_by_meshcore.<narzedzie> mowia, ze to MY zainstalowalismy dane narzedzie, wiec tylko wtedy wolno je odinstalowac.
function Get-RemoteChoice {
    if ($Remote) { return $Remote }
    if ($InstallCloudflared) { return 'cloudflare' }
    if ($Silent) { return 'none' }
    Say ''
    Say (T 'Dostep zdalny (spoza sieci domowej), opcjonalnie:' 'Remote access (from outside the home network), optional:')
    Say (T '  1) nie potrzebuje (tylko siec lokalna)          [domyslnie]' '  1) not needed (local network only)          [default]')
    Say (T '  2) Cloudflare (tunel pod adresem https)' '  2) Cloudflare (tunnel at an https address)')
    Say (T '  3) Tailscale (prywatna siec, bez publicznego adresu)' '  3) Tailscale (private network, no public address)')
    Say (T '  4) oba' '  4) both')
    switch ((Read-Host '> [1-4]').Trim()) { '2' { return 'cloudflare' } '3' { return 'tailscale' } '4' { return 'both' } default { return 'none' } }
}
function Find-Tailscale {
    $c = Get-Command tailscale -ErrorAction SilentlyContinue
    if ($c) { return $c.Source }
    foreach ($p in @((Join-Path $env:ProgramFiles 'Tailscale\tailscale.exe'), (Join-Path ${env:ProgramFiles(x86)} 'Tailscale\tailscale.exe'))) { if ($p -and (Test-Path $p)) { return $p } }
    return $null
}
function Set-Marker([string]$dataDir, [string]$name, [bool]$on) {
    $f = Join-Path $dataDir ".installed_by_meshcore.$name"
    if ($on) { New-Item -ItemType Directory -Force $dataDir | Out-Null; Set-Content -Path $f -Value '1' } elseif (Test-Path $f) { Remove-Item $f -Force }
}
function Test-Marker([string]$dataDir, [string]$name) { Test-Path (Join-Path $dataDir ".installed_by_meshcore.$name") }
function Set-RemoteJson([string]$dataDir, [string]$key, $value) {
    $p = Join-Path $dataDir 'remote.json'
    if (-not (Test-Path $p)) { return }
    try {
        $j = Get-Content $p -Raw -Encoding UTF8 | ConvertFrom-Json
        $j | Add-Member -NotePropertyName $key -NotePropertyValue $value -Force
        [IO.File]::WriteAllText($p, ($j | ConvertTo-Json -Depth 6), (New-Object Text.UTF8Encoding($false)))
    } catch { Say ((T 'Nie udalo sie zmienic remote.json: ' 'Could not change remote.json: ') + $_.Exception.Message) 'Yellow' }
}
function Install-Cloudflared([string]$Target, [string]$DataDir) {
    $cfExe = Join-Path $Target 'bin\cloudflared.exe'
    if (Test-Path $cfExe) { Say (T 'cloudflared jest juz w folderze programu.' 'cloudflared is already in the program folder.'); return }
    $cfSystem = Get-Command cloudflared -ErrorAction SilentlyContinue
    if ($cfSystem) { Say ((T 'cloudflared znaleziony w systemie: ' 'cloudflared found on the system: ') + $cfSystem.Source); return }
    Step 'cloudflared'
    if ($DryRun) { Say (T '(DryRun) pobralbym najnowsze wydanie z GitHub i sprawdzil sume SHA256' '(DryRun) would download the latest release from GitHub and verify its SHA256'); return }
    New-Item -ItemType Directory -Force $Work | Out-Null
    $rel = Invoke-RestMethod -Uri 'https://api.github.com/repos/cloudflare/cloudflared/releases/latest' -Headers @{ 'User-Agent' = 'MeshCorePC-installer' }
    $asset = $rel.assets | Where-Object { $_.name -eq 'cloudflared-windows-amd64.exe' } | Select-Object -First 1
    if (-not $asset) { Say (T 'Nie znalazlem pliku cloudflared dla Windows. Pomijam.' 'Could not find the Windows cloudflared file. Skipping.') 'Yellow'; return }
    New-Item -ItemType Directory -Force (Split-Path $cfExe) | Out-Null
    $tmp = Join-Path $Work 'cloudflared.exe'
    Say ((T 'Pobieram ' 'Downloading ') + $rel.tag_name)
    Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $tmp -UseBasicParsing
    $expected = if ($asset.digest -match '^sha256:(.+)$') { $Matches[1].ToUpper() } else { $null }
    $actual = (Get-FileHash $tmp -Algorithm SHA256).Hash
    if (-not $expected) { Remove-Item $tmp -Force; Say (T 'GitHub nie podal sumy kontrolnej pliku: nie instaluje cloudflared.' 'GitHub gave no checksum for the file: not installing cloudflared.') 'Yellow' }
    elseif ($expected -ne $actual) { Remove-Item $tmp -Force; Say (T 'Suma kontrolna cloudflared sie nie zgadza: nie instaluje go.' 'The cloudflared checksum does not match: not installing it.') 'Yellow' }
    elseif (((Get-AuthenticodeSignature $tmp).Status -ne 'Valid') -or ((Get-AuthenticodeSignature $tmp).SignerCertificate.Subject -notlike '*Cloudflare*')) { Remove-Item $tmp -Force; Say (T 'Podpis cloudflared jest nieprawidlowy: nie instaluje go.' 'The cloudflared signature is not valid: not installing it.') 'Yellow' }
    else { Move-Item $tmp $cfExe -Force; Set-Marker $DataDir 'cloudflared' $true; Say ((T 'cloudflared zainstalowany (suma SHA256 zgodna): ' 'cloudflared installed (SHA256 matches): ') + $rel.tag_name) 'Green' }
}
function Install-Tailscale([string]$DataDir) {
    Step 'Tailscale'
    $tsExe = Find-Tailscale
    if ($tsExe) { Say ((T 'Tailscale znaleziony: ' 'Tailscale found: ') + $tsExe) }
    elseif ($DryRun) { Say (T '(DryRun) zainstalowalbym Tailscale przez winget (pakiet Tailscale.Tailscale)' '(DryRun) would install Tailscale through winget (package Tailscale.Tailscale)') }
    else {
        $wg = Get-Command winget -ErrorAction SilentlyContinue
        $go = $false
        if ($wg) { $go = $Silent -or (Ask-YesNo 'Zainstalowac Tailscale przez winget (oficjalny pakiet Tailscale.Tailscale; Windows poprosi o zgode administratora)?' 'Install Tailscale through winget (the official Tailscale.Tailscale package; Windows will ask for administrator approval)?' $true) }
        if ($go) {
            & winget install --id Tailscale.Tailscale -e --accept-source-agreements --accept-package-agreements
            if (Find-Tailscale) { Set-Marker $DataDir 'tailscale' $true }   # to my go zainstalowalismy: tylko wtedy wolno go pozniej odinstalowac
            else { Say (T 'Nie udalo sie zainstalowac Tailscale przez winget. Pobierz instalator: https://tailscale.com/download/windows' 'Installing Tailscale through winget failed. Download the installer: https://tailscale.com/download/windows') 'Yellow' }
        }
        elseif (-not $wg) { Say (T 'Brak winget. Pobierz i zainstaluj Tailscale: https://tailscale.com/download/windows' 'winget is not available. Download and install Tailscale: https://tailscale.com/download/windows') 'Yellow' }
        else { Say (T 'Pominieto Tailscale (mozesz zainstalowac go pozniej: https://tailscale.com/download/windows).' 'Skipped Tailscale (you can install it later: https://tailscale.com/download/windows).') }
    }
    Say (T 'Zaloguj sie do Tailscale w jego aplikacji (ikona przy zegarze), potem w MeshCore PC: zakladka Dostep zdalny -> Tailscale.' 'Sign in to Tailscale in its app (tray icon), then in MeshCore PC: Remote access tab -> Tailscale.')
}
function Install-Remote([string]$Sel, [string]$Target, [string]$DataDir) {
    if ($Sel -in @('cloudflare', 'both')) { Install-Cloudflared $Target $DataDir }
    if ($Sel -in @('tailscale', 'both')) { Install-Tailscale $DataDir }
    if ($Sel -ne 'none') { Say (T 'Dostep zdalny wlaczysz w programie: zakladka Dostep zdalny (najpierw ustaw haslo). Do tego czasu nic nie jest wystawione na zewnatrz.' 'Turn remote access on in the program: Remote access tab (set a password first). Until then nothing is exposed.') }
}
function Remove-RemoteAccess([string]$What, [string]$Target, [string]$DataDir) {
    if ($What -in @('cloudflare', 'both')) {
        Step (T 'Usuwam cloudflared' 'Removing cloudflared')
        $cfExe = Join-Path $Target 'bin\cloudflared.exe'
        if ($DryRun) { Say (T '(DryRun) usunalbym bin\cloudflared.exe i wyczyscil token tunelu' '(DryRun) would delete bin\cloudflared.exe and clear the tunnel token') }
        else {
            Set-RemoteJson $DataDir 'token' ''
            try { if (Test-Path $cfExe) { Remove-Item $cfExe -Force -ErrorAction Stop }; Set-Marker $DataDir 'cloudflared' $false
                  Say (T 'cloudflared usuniety z folderu programu, zapisany token tunelu wyczyszczony (cloudflared z systemu zostaje).' 'cloudflared removed from the program folder, the saved tunnel token cleared (a cloudflared installed on the system stays).') 'Green' }
            catch { Say (T 'Nie moge usunac cloudflared (uzywany?): wylacz tunel i zamknij program, potem sprobuj jeszcze raz.' 'Cannot remove cloudflared (in use?): turn the tunnel off and close the program, then try again.') 'Yellow' }
        }
    }
    if ($What -in @('tailscale', 'both')) {
        Step (T 'Odlaczam Tailscale od MeshCore' 'Disconnecting Tailscale from MeshCore')
        if ($DryRun) { Say (T '(DryRun) wylaczylbym dostep przez Tailscale w programie, zdjal serve i (jesli instalowal go nasz instalator) odinstalowal przez winget' '(DryRun) would turn off Tailscale access in the program, remove serve and (if our installer installed it) uninstall it through winget') }
        else {
            Set-RemoteJson $DataDir 'ts_allow' $false
            $ts = Find-Tailscale
            if ($ts) { & $ts serve --https=443 off 2>$null | Out-Null }
            if ((Test-Marker $DataDir 'tailscale') -and $ts) {
                if ($Silent -or (Ask-YesNo 'Tailscale zainstalowal ten instalator. Odinstalowac program Tailscale z tego komputera?' 'This installer installed Tailscale. Uninstall the Tailscale program from this computer?' $true)) {
                    if (Get-Command winget -ErrorAction SilentlyContinue) {
                        & $ts logout 2>$null | Out-Null
                        & winget uninstall --id Tailscale.Tailscale -e
                        if (-not (Find-Tailscale)) { Set-Marker $DataDir 'tailscale' $false; Say (T 'Tailscale odinstalowany; dostep przez Tailscale w programie wylaczony.' 'Tailscale uninstalled; access through Tailscale turned off in the program.') 'Green' }
                        else { Say (T 'Nie udalo sie odinstalowac Tailscale: zrob to w Ustawienia -> Aplikacje.' 'Could not uninstall Tailscale: do it in Settings -> Apps.') 'Yellow' }
                    } else { Say (T 'Brak winget: odinstaluj Tailscale w Ustawienia -> Aplikacje.' 'winget is not available: uninstall Tailscale in Settings -> Apps.') 'Yellow' }
                } else { Say (T 'Tailscale zostaje na komputerze; dostep przez niego w programie wylaczony.' 'Tailscale stays on the computer; access through it turned off in the program.') }
            } else { Say (T 'Tailscale byl na tym komputerze wczesniej (albo juz go nie ma): nie odinstalowuje programu, tylko odlaczylem go od MeshCore (dostep wylaczony, HTTPS serve zdjety).' 'Tailscale was on this computer before (or is already gone): I do not uninstall the program, I only disconnected it from MeshCore (access off, HTTPS serve removed).') }
        }
    }
}

# ---------------------------------------------------------------- start
Start-Transcript -Path ($Log + '.transcript') -ErrorAction SilentlyContinue | Out-Null
Say ''
Say ("MeshCore PC $Version - " + (T 'instalator' 'installer')) 'Green'
Say ((T 'Dziennik: ' 'Log: ') + $Log)
if ($DryRun) { Say (T '[DryRun] Python i cloudflared nie beda instalowane.' '[DryRun] Python and cloudflared will not be installed.') 'Yellow' }

# tylko dostep zdalny: doinstalowanie albo usuniecie na istniejacej instalacji (bez Pythona, bibliotek i kopiowania plikow)
if ($RemoteOnly -or $RemoveRemote) {
    $rp0 = $null
    try { $rp0 = Get-ItemProperty $RegKey -ErrorAction Stop } catch {}
    $Target = if ($InstallDir) { [IO.Path]::GetFullPath($InstallDir).TrimEnd('\') } elseif ($rp0) { $rp0.InstallDir } else { $null }
    if (-not $Target -or -not (Test-Path (Join-Path $Target 'server.py'))) { Fail (T 'Nie znaleziono instalacji MeshCore PC (uruchom najpierw zwykla instalacje).' 'No MeshCore PC installation found (run the normal installation first).') }
    $ptr0 = Join-Path $Target 'datadir.txt'
    $dd0 = if (Test-Path $ptr0) { [Environment]::ExpandEnvironmentVariables((Get-Content $ptr0 -Encoding UTF8 | Select-Object -First 1).Trim()) } else { Join-Path $Target 'data' }
    New-Item -ItemType Directory -Force $Work | Out-Null
    Say ((T 'Instalacja: ' 'Installation: ') + $Target)
    if ($RemoveRemote -and $RemoveRemote -ne 'none') { Remove-RemoteAccess $RemoveRemote $Target $dd0 }
    if ($RemoteOnly) {
        $sel0 = Get-RemoteChoice
        if ($sel0 -eq 'none') { Say (T 'Nic do zrobienia.' 'Nothing to do.') } else { Install-Remote $sel0 $Target $dd0 }
    }
    Say (T 'Gotowe.' 'Done.') 'Green'
    Stop-Transcript | Out-Null
    exit 0
}

# 1. wczesniejsza instalacja
Step (T 'Szukam wczesniejszej instalacji' 'Looking for a previous installation')
$prev = $null
try {
    $rp = Get-ItemProperty $RegKey -ErrorAction Stop
    if ($rp.InstallDir -and (Test-Path (Join-Path $rp.InstallDir 'server.py'))) { $prev = $rp }
} catch {}
$prevVersion = $null
if ($prev) {
    $prevVersion = (Get-Content (Join-Path $prev.InstallDir 'VERSION') -ErrorAction SilentlyContinue | Select-Object -First 1)
    Say ((T 'Znaleziono: ' 'Found: ') + $prev.InstallDir + ' (' + (T 'wersja ' 'version ') + $(if ($prevVersion) { $prevVersion } else { '?' }) + ')')
} else { Say (T 'Nie znaleziono (nowa instalacja).' 'None found (new installation).') }

# 2. folder instalacji
Step (T 'Folder instalacji' 'Install folder')
$Target = $InstallDir
if (-not $Target) {
    if ($prev -and (Ask-YesNo "Zaktualizowac instalacje w $($prev.InstallDir)?" "Update the installation in $($prev.InstallDir)?" $true)) { $Target = $prev.InstallDir }
}
if (-not $Target) {
    $def = Join-Path $env:LOCALAPPDATA 'Programs\MeshCore-PC'
    if ($Silent) { $Target = $def } else {
        while (-not $Target) {
            $a = Read-Host ((T 'Folder instalacji' 'Install folder') + " [$def]  (Enter = " + (T 'ten' 'this') + ', B = ' + (T 'przegladaj' 'browse') + ', ' + (T 'albo wpisz sciezke' 'or type a path') + ')')
            if ($a.Trim() -eq '') { $Target = $def }
            elseif ($a.Trim().ToLower() -eq 'b') { $s = Select-Folder $def; if ($s) { $Target = $s } }
            else { $Target = $a.Trim('"').Trim() }
        }
    }
}
$Target = [IO.Path]::GetFullPath([Environment]::ExpandEnvironmentVariables($Target)).TrimEnd('\')
if ($Target.Length -le 3) { Fail (T 'Nie instaluj w glownym katalogu dysku.' 'Do not install in a drive root.') }
$inPlace = Same-Path $Target $Src
if (-not $inPlace -and ($Src.TrimEnd('\') + '\').StartsWith($Target + '\', [StringComparison]::OrdinalIgnoreCase)) { Fail (T 'Folder instalacji nie moze zawierac folderu z instalatorem.' 'The install folder cannot contain the installer folder.') }
if (-not $inPlace -and ($Target + '\').StartsWith($Src.TrimEnd('\') + '\', [StringComparison]::OrdinalIgnoreCase)) { Fail (T 'Folder instalacji nie moze byc wewnatrz folderu z instalatorem.' 'The install folder cannot be inside the installer folder.') }
if ((Test-Path $Target) -and (Get-ChildItem $Target -Force -ErrorAction SilentlyContinue | Select-Object -First 1) -and -not (Test-Path (Join-Path $Target 'server.py'))) {
    if (-not (Ask-YesNo "Folder $Target nie jest pusty i nie zawiera MeshCore PC. Kontynuowac?" "Folder $Target is not empty and has no MeshCore PC. Continue?" $false)) { Fail (T 'Anulowano.' 'Cancelled.') 2 }
}
try { New-Item -ItemType Directory -Force $Target | Out-Null; $t = Join-Path $Target '.write_test'; Set-Content $t 'x'; Remove-Item $t } catch { Fail ((T 'Nie moge zapisac w folderze: ' 'Cannot write to the folder: ') + $Target) }
$isUpdate = Test-Path (Join-Path $Target 'server.py')
$oldVer = if ($isUpdate) { (Get-Content (Join-Path $Target 'VERSION') -ErrorAction SilentlyContinue | Select-Object -First 1) } else { $null }
Say ((T 'Folder: ' 'Folder: ') + $Target + $(if ($isUpdate) { (T ' (aktualizacja z wersji ' ' (update from version ') + $(if ($oldVer) { $oldVer } else { '?' }) + ')' } else { '' }))

# 3. dane
Step (T 'Dane (ustawienia, baza, kopie)' 'Data (settings, database, backups)')
$dataMode = 'new'; $dataFrom = $null
$targetData = Get-DataDirOf $Target
if ($DataDir) {
    $DataDir = [IO.Path]::GetFullPath([Environment]::ExpandEnvironmentVariables($DataDir)).TrimEnd('\')
    $finalData = $DataDir
    $dataMode = if (Test-HasData $DataDir) { 'existing' } else { 'new' }
} elseif ($isUpdate -and (Test-HasData $targetData)) {
    $finalData = $targetData; $dataMode = 'existing'
} else {
    $cands = @(); $fromPrev = $false
    if ($prev) { $pd = Get-DataDirOf $prev.InstallDir; if ((Test-HasData $pd) -and -not (Same-Path $pd (Join-Path $Target 'data'))) { $cands += $pd; $fromPrev = $true } }
    $sd = Get-DataDirOf $Src
    if ((Test-HasData $sd) -and -not (Same-Path $sd (Join-Path $Target 'data')) -and ($cands -notcontains $sd)) { $cands += $sd }
    $finalData = Join-Path $Target 'data'
    if ($cands.Count -gt 0) {
        $dataFrom = $cands[0]
        Say ((T 'Znaleziono dane wczesniejszej instalacji: ' 'Found data from a previous installation: ') + $dataFrom)
        # dane zarejestrowanej instalacji: domyslnie w miejscu; dane tylko lezace obok instalatora (np. w sklonowanym repozytorium): domyslnie kopia
        $defMode = if ($fromPrev) { 'inplace' } else { 'copy' }
        $mode = $ReuseData
        if (-not $mode) {
            if ($Silent) { $mode = $defMode } else {
                $n1 = if ($defMode -eq 'inplace') { (T ' (domyslnie)' ' (default)') } else { '' }
                $n2 = if ($defMode -eq 'copy') { (T ' (domyslnie)' ' (default)') } else { '' }
                Say ((T '  1 = uzywaj tych danych w miejscu' '  1 = use that data in place') + $n1)
                Say ((T '  2 = skopiuj je do nowej instalacji (oryginal zostaje)' '  2 = copy it into the new installation (the original stays)') + $n2)
                Say (T '  3 = zacznij od zera (nic nie usuwam)' '  3 = start fresh (nothing is deleted)')
                $a = (Read-Host (T 'Wybor' 'Choice')).Trim()
                $mode = switch ($a) { '1' { 'inplace' } '2' { 'copy' } '3' { 'new' } default { $defMode } }
            }
        }
        switch ($mode) {
            'inplace' { $finalData = $dataFrom; $dataMode = 'existing' }
            'copy' { $dataMode = 'copy' }
            default { $dataMode = 'new' }
        }
    }
}
Say ((T 'Folder danych: ' 'Data folder: ') + $finalData + ' [' + $dataMode + ']')

# 4. Python
Step (T 'Python' 'Python')
$py = $null
if (-not $IgnoreInstalledPython) { $py = Find-Python }
if ($py) { Say ((T 'Znaleziono Python ' 'Found Python ') + $py.Version + ': ' + $py.Exe) }
else {
    Say (T 'Nie znaleziono Pythona 3.11+ (64-bit).' 'Python 3.11+ (64-bit) was not found.') 'Yellow'
    if (-not (Ask-YesNo "Zainstalowac Pythona $PyVersion?" "Install Python $PyVersion?" $true)) { Fail (T 'Python jest wymagany. Zainstaluj Pythona 3.11+ z python.org i uruchom instalator ponownie.' 'Python is required. Install Python 3.11+ from python.org and run the installer again.') 2 }
    $py = Install-Python
    if (-not $py -and -not $DryRun) { Fail (T 'Nie udalo sie zainstalowac Pythona.' 'Python could not be installed.') }
    if ($py) { Say ((T 'Zainstalowano Python ' 'Installed Python ') + $py.Version + ': ' + $py.Exe) 'Green' }
}
if (-not $py) { Say (T '[DryRun] dalsze kroki wymagaja Pythona; koncze.' '[DryRun] later steps need Python; stopping.') 'Yellow'; Stop-Transcript | Out-Null; exit 0 }

# 5. czy dane wymagaja zmian (sprawdzenie bez zmieniania czegokolwiek)
Step (T 'Sprawdzam, czy dane wymagaja aktualizacji' 'Checking whether the data needs updating')
$chkDir = if ($dataMode -eq 'copy') { $dataFrom } else { $finalData }
if ($dataMode -ne 'new' -or (Test-HasData $chkDir)) {
    $eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'   # PS 5.1: stderr natywnego programu nie moze przerywac skryptu
    $out = & $py.Exe (Join-Path $Src 'migrate.py') --data $chkDir --check 2>&1 | ForEach-Object { "$_" }
    $code = $LASTEXITCODE
    $ErrorActionPreference = $eap
    $out | ForEach-Object { Say ('  ' + $_) }
    if ($code -eq 3) { Fail (T 'Te dane pochodza z NOWSZEJ wersji programu. Nic nie zmieniono. Uzyj nowszego instalatora.' 'This data comes from a NEWER version of the program. Nothing was changed. Use a newer installer.') 3 }
    if ($code -ne 0) { Fail (T 'Nie mozna odczytac danych (patrz wyzej).' 'The data cannot be read (see above).') }
} else { Say (T 'Nowe dane: zostana utworzone przy pierwszym uruchomieniu.' 'New data: will be created.') }

# 6. zatrzymanie dzialajacego programu
Stop-Instances $Target @($chkDir, $finalData)

# 7-11: od tego miejsca wszystko jest cofane do kopii poprzedniej wersji, gdy cos sie nie powiedzie
if ($isUpdate) {
    $bk = New-ProgramBackup $oldVer
    $script:Rb = @{ Dir = $bk; Armed = $true; DataBackup = $null; FinalData = $finalData; VenvOld = $null; PipTouched = $false }
    Say ((T 'Kopia poprzedniej wersji: ' 'Previous version backup: ') + $bk)
}
try {
# 7. pliki programu
Step (T 'Kopiuje pliki programu' 'Copying program files')
if ($inPlace) { Say (T 'Instalator uruchomiony w folderze docelowym: pomijam kopiowanie.' 'Installer runs from the target folder: skipping copy.') }
else {
    foreach ($d in $ProgDirs) { $p = Join-Path $Target $d; if (Test-Path $p) { Remove-Item $p -Recurse -Force } }
    foreach ($f in $ProgFiles) {
        $s = Join-Path $Src $f
        if (Test-Path $s) { Copy-Item $s (Join-Path $Target $f) -Force }
    }
    foreach ($d in $ProgDirs) {
        $s = Join-Path $Src $d
        if (Test-Path $s) { Copy-Item $s (Join-Path $Target $d) -Recurse -Force }
    }
    Get-ChildItem $Target -Recurse -Directory -Filter '__pycache__' -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notlike "*\venv\*" } | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
}
Say (T 'Gotowe.' 'Done.')

# 8. srodowisko Python
Step (T 'Srodowisko Python i biblioteki' 'Python environment and libraries')
$venvPy = Join-Path $Target 'venv\Scripts\python.exe'
$needVenv = $true
if (Test-Path $venvPy) {
    $vv = Test-PythonExe $venvPy
    if ($vv -and $vv -eq $py.Version) { $needVenv = $false }
    elseif ($vv) { Say (T 'Srodowisko jest w innej wersji Pythona: tworze od nowa.' 'The environment uses a different Python version: recreating.') }
    else { Say (T 'Srodowisko jest uszkodzone: tworze od nowa.' 'The environment is broken: recreating.') }
} elseif (Test-Path (Join-Path $Target 'venv')) { Say (T 'Srodowisko jest uszkodzone (brak python.exe): tworze od nowa.' 'The environment is broken (python.exe missing): recreating.') }
$venvDir = Join-Path $Target 'venv'
$buildPy = $venvPy; $swapVenv = $false
if ($needVenv) {
    $createAt = $venvDir
    if (Test-Path $venvDir) { $createAt = "$venvDir.new"; $swapVenv = $true }   # istniejace srodowisko zostaje nietkniete, dopoki nowe nie bedzie gotowe
    if (Test-Path $createAt) { Remove-Item $createAt -Recurse -Force }
    $p = Start-Process -FilePath $py.Exe -ArgumentList '-m', 'venv', ('"' + $createAt + '"') -Wait -PassThru -NoNewWindow
    $buildPy = Join-Path $createAt 'Scripts\python.exe'
    if ($p.ExitCode -ne 0 -or -not (Test-Path $buildPy)) { Fail (T 'Nie udalo sie utworzyc srodowiska Python (venv).' 'Could not create the Python environment (venv).') }
}
Say (T 'Instaluje biblioteki (wymaga internetu, moze potrwac kilka minut)...' 'Installing libraries (needs internet, may take a few minutes)...')
$pipOut = Join-Path $Work 'pip.out.txt'; $pipErr = Join-Path $Work 'pip.err.txt'
New-Item -ItemType Directory -Force $Work | Out-Null
if ($script:Rb -and -not $swapVenv) { $script:Rb.PipTouched = $true }
$p = Start-Process -FilePath $buildPy -ArgumentList '-m', 'pip', 'install', '--disable-pip-version-check', '-r', ('"' + (Join-Path $Target 'requirements.txt') + '"') `
    -Wait -PassThru -NoNewWindow -RedirectStandardOutput $pipOut -RedirectStandardError $pipErr
Get-Content $pipOut, $pipErr -ErrorAction SilentlyContinue | ForEach-Object { Add-Content $Log $_ }
if ($p.ExitCode -ne 0) { Say ((Get-Content $pipErr -ErrorAction SilentlyContinue | Select-Object -Last 8) -join "`n") 'Red'; Fail (T 'Instalacja bibliotek nie powiodla sie (czy jest internet?).' 'Installing the libraries failed (is there an internet connection?).') }
if ($swapVenv) {   # nowe srodowisko gotowe: podmieniamy je za stare (stare zostaje do konca instalacji)
    if (Test-Path "$venvDir.old") { Remove-Item "$venvDir.old" -Recurse -Force }
    Rename-Item -Path $venvDir -NewName 'venv.old'
    if ($script:Rb) { $script:Rb.VenvOld = "$venvDir.old" }
    Rename-Item -Path "$venvDir.new" -NewName 'venv'
}
Say (T 'Biblioteki zainstalowane.' 'Libraries installed.')

# 9. dane: kopiowanie, wskaznik folderu danych, migracja
Step (T 'Przygotowuje dane' 'Preparing data')
New-Item -ItemType Directory -Force $finalData | Out-Null
if ($dataMode -eq 'copy') {
    Say ((T 'Kopiuje dane z ' 'Copying data from ') + $dataFrom)
    $copyPy = "import os, shutil, sqlite3, sys`nsrc, dst = sys.argv[1], sys.argv[2]`nfor root, dirs, files in os.walk(src):`n    rel = os.path.relpath(root, src); out = os.path.join(dst, rel) if rel != '.' else dst; os.makedirs(out, exist_ok=True)`n    for f in files:`n        s, d = os.path.join(root, f), os.path.join(out, f)`n        if f in ('mesh.db-wal', 'mesh.db-shm'): continue`n        if f == 'mesh.db':`n            a, b = sqlite3.connect(s), sqlite3.connect(d); a.backup(b); b.close(); a.close()`n        else: shutil.copy2(s, d)`n"
    $cf = Join-Path $Work 'copy_data.py'; Set-Content -Path $cf -Value $copyPy -Encoding UTF8
    & $venvPy $cf $dataFrom $finalData
    if ($LASTEXITCODE -ne 0) { Fail (T 'Kopiowanie danych nie powiodlo sie.' 'Copying the data failed.') }
}
$ptr = Join-Path $Target 'datadir.txt'
if (Same-Path $finalData (Join-Path $Target 'data')) { if (Test-Path $ptr) { Remove-Item $ptr -Force } }
else { [IO.File]::WriteAllText($ptr, $finalData + "`r`n", (New-Object Text.UTF8Encoding($false))) }
$t9 = Get-Date
$eap = $ErrorActionPreference; $ErrorActionPreference = 'Continue'
$out = & $venvPy (Join-Path $Target 'migrate.py') --data $finalData 2>&1 | ForEach-Object { "$_" }
$code = $LASTEXITCODE
$ErrorActionPreference = $eap
$out | ForEach-Object { Say ('  ' + $_) }
$ub = Join-Path $finalData 'upgrade_backup'
if ($script:Rb -and (Test-Path $ub)) {
    $nb = Get-ChildItem $ub -Directory | Where-Object { $_.CreationTime -ge $t9.AddSeconds(-2) } | Sort-Object CreationTime | Select-Object -Last 1
    if ($nb) { $script:Rb.DataBackup = $nb.FullName }   # migracja zrobila kopie: do niej cofniemy dane przy bledzie
}
if ($code -eq 3) { Fail (T 'Dane pochodza z nowszej wersji programu.' 'The data comes from a newer version of the program.') 3 }
if ($code -ne 0) { Fail (T 'Aktualizacja danych nie powiodla sie. Kopia przed zmianami jest w folderze upgrade_backup.' 'Updating the data failed. A pre-change backup is in the upgrade_backup folder.') }

# 10. dostep zdalny (opcjonalnie): Cloudflare (tunel) i/albo Tailscale (prywatna siec); funkcje wyzej
Install-Remote (Get-RemoteChoice) $Target $finalData

# 11. skroty i wpis w rejestrze
Step (T 'Skroty i rejestracja programu' 'Shortcuts and registration')
$icon = Join-Path $Target 'assets\icon.ico'
function New-Shortcut([string]$path, [string]$targetPath, [string]$desc) {
    $ws = New-Object -ComObject WScript.Shell
    $sc = $ws.CreateShortcut($path)
    $sc.TargetPath = $targetPath; $sc.WorkingDirectory = $Target; $sc.Description = $desc
    if (Test-Path $icon) { $sc.IconLocation = $icon }
    $sc.WindowStyle = 7
    $sc.Save()
}
$menuDir = Join-Path $env:APPDATA 'Microsoft\Windows\Start Menu\Programs\MeshCore PC'
$desk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'MeshCore PC.lnk'
if (-not $NoShortcuts) {
    if (Ask-YesNo 'Utworzyc skrot w menu Start?' 'Create a Start menu shortcut?' $true) {
        New-Item -ItemType Directory -Force $menuDir | Out-Null
        New-Shortcut (Join-Path $menuDir 'MeshCore PC.lnk') (Join-Path $Target 'start.bat') 'MeshCore PC'
        New-Shortcut (Join-Path $menuDir ((T 'Odinstaluj MeshCore PC' 'Uninstall MeshCore PC') + '.lnk')) (Join-Path $Target 'uninstall.bat') 'Uninstall MeshCore PC'
        Say (T 'Skrot w menu Start: gotowy.' 'Start menu shortcut: done.')
    }
    if ($DesktopShortcut -or ((-not $Silent) -and (Ask-YesNo 'Utworzyc skrot na pulpicie?' 'Create a desktop shortcut?' $false))) {
        New-Shortcut $desk (Join-Path $Target 'start.bat') 'MeshCore PC'
        Say (T 'Skrot na pulpicie: gotowy.' 'Desktop shortcut: done.')
    }
}
if (-not (Test-Path $RegKey)) { New-Item -Path $RegKey -Force | Out-Null }
New-ItemProperty -Path $RegKey -Name InstallDir -Value $Target -Force | Out-Null
New-ItemProperty -Path $RegKey -Name DataDir -Value $finalData -Force | Out-Null
New-ItemProperty -Path $RegKey -Name Version -Value $Version -Force | Out-Null
New-ItemProperty -Path $RegKey -Name PythonExe -Value $py.Exe -Force | Out-Null
New-ItemProperty -Path $RegKey -Name MenuDir -Value $menuDir -Force | Out-Null
New-ItemProperty -Path $RegKey -Name DesktopLink -Value $desk -Force | Out-Null
if (-not (Test-Path $UninstKey)) { New-Item -Path $UninstKey -Force | Out-Null }
$size = [int]((Get-ChildItem $Target -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.FullName -notlike "$finalData\*" } | Measure-Object Length -Sum).Sum / 1KB)
$vals = @{ DisplayName = 'MeshCore PC'; DisplayVersion = $Version; Publisher = 'YeezyBuck'; InstallLocation = $Target; DisplayIcon = $icon
           UninstallString = ('"' + (Join-Path $Target 'uninstall.bat') + '"'); URLInfoAbout = 'https://github.com/YeezyBuck/MeshCore-PC' }
foreach ($k in $vals.Keys) { New-ItemProperty -Path $UninstKey -Name $k -Value $vals[$k] -Force | Out-Null }
New-ItemProperty -Path $UninstKey -Name EstimatedSize -Value $size -PropertyType DWord -Force | Out-Null
New-ItemProperty -Path $UninstKey -Name NoModify -Value 1 -PropertyType DWord -Force | Out-Null
New-ItemProperty -Path $UninstKey -Name NoRepair -Value 1 -PropertyType DWord -Force | Out-Null
Say (T 'Zarejestrowano w "Aplikacje i funkcje".' 'Registered in "Apps & features".')


} catch {
    Say ((T 'BLAD: ' 'ERROR: ') + $_.Exception.Message) 'Red'
    if ($script:Rb -and $script:Rb.Armed) { Restore-Program }
    Say ((T 'Dziennik instalacji: ' 'Install log: ') + $Log)
    Stop-Transcript | Out-Null
    exit 1
}
if ($script:Rb) {
    $script:Rb.Armed = $false   # sukces: nie cofamy; stare srodowisko juz niepotrzebne
    if ($script:Rb.VenvOld -and (Test-Path $script:Rb.VenvOld)) { Remove-Item $script:Rb.VenvOld -Recurse -Force -ErrorAction SilentlyContinue }
}

# 12. koniec
Step (T 'Gotowe' 'Done')
Say ("MeshCore PC $Version " + (T 'zainstalowany w: ' 'installed in: ') + $Target) 'Green'
Say ((T 'Dane: ' 'Data: ') + $finalData)
if ($script:Rb) { Say ((T 'Kopia poprzedniej wersji programu: ' 'Previous program version backup: ') + $script:Rb.Dir) }
Say (T 'Uruchomienie: skrot "MeshCore PC" w menu Start albo start.bat w folderze instalacji.' 'Start it from the "MeshCore PC" Start menu shortcut or start.bat in the install folder.')
Stop-Transcript | Out-Null
if (-not $NoLaunch -and -not $Silent) {
    if (Ask-YesNo 'Uruchomic MeshCore PC teraz?' 'Start MeshCore PC now?' $true) { Start-Process -FilePath (Join-Path $Target 'start.bat') -WorkingDirectory $Target }
}
exit 0
