"""Sprawdzanie i instalowanie aktualizacji z GitHub (archiwum ZIP galezi main).

Jak rozpoznajemy, czy repozytorium jest nowsze: GitHub podaje liste plikow z ich sumami (hash blob, jak liczy git).
Liczymy te same sumy dla plikow programu i porownujemy. Nie potrzeba gita ani zapisanego numeru commita, wiec dziala dla
instalacji z ZIP-a i z instalatora. Zakres porownania to dokladnie to, co kopiuje instalator (PROG_FILES, PROG_DIRS).

Instalacja: pobranie ZIP-a konkretnego commita, kontrola sum kazdego pliku wzgledem drzewa tego commita, a potem
uruchomienie istniejacego instalatora (tools/install.ps1) przez pomocniczy skrypt PowerShell po zakonczeniu serwera.
Instalator robi kopie poprzedniej wersji, migracje danych i cofniecie przy bledzie.
"""
import asyncio
import datetime
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import zipfile

import aiohttp

from i18n import tr

REPO = "YeezyBuck/MeshCore-PC"
BRANCH = "main"
API = "https://api.github.com"
ZIP_HOST = "https://codeload.github.com"
ALLOWED_HOSTS = {"api.github.com", "codeload.github.com"}
UA = "MeshCore-PC-update-check"
MAX_ZIP = 40 * 1024 * 1024

# musi byc zgodne z $ProgFiles / $ProgDirs w tools/install.ps1 (sprawdza to selftest)
PROG_FILES = ("server.py", "remote.py", "i18n.py", "migrate.py", "updater.py", "requirements.txt", "VERSION", "LICENSE", "README.md",
              "README.pl.md", "SECURITY.md", "THIRD_PARTY_NOTICES.md", "start.bat", "uninstall.bat", "selftest.py",
              "selftest_remote.py")
PROG_DIRS = ("web", "tools", "assets")

LAST = {}  # wynik ostatniego sprawdzenia (apply instaluje dokladnie ten commit)


class UpdateError(Exception):
    pass


def in_scope(path):
    parts = path.split("/")
    return "__pycache__" not in parts and (path in PROG_FILES or parts[0] in PROG_DIRS)


def blob_shas(data):
    """Sumy blob (git) pliku: surowa i z koncami linii LF (repo trzyma LF, a Windows moze miec CRLF)."""
    out = set()
    for d in (data, data.replace(b"\r\n", b"\n")):
        out.add(hashlib.sha1(b"blob %d\0" % len(d) + d).hexdigest())
    return out


def compare(root, remote_files):
    """Porownanie plikow lokalnych z lista z GitHub: (zmienione, brakujace, liczba identycznych)."""
    changed, missing, same = [], [], 0
    for path, sha in sorted(remote_files.items()):
        try:
            with open(os.path.join(root, *path.split("/")), "rb") as f:
                data = f.read()
        except OSError:
            missing.append(path)
            continue
        if sha in blob_shas(data):
            same += 1
        else:
            changed.append(path)
    return changed, missing, same


def iso_ts(s):
    return datetime.datetime.fromisoformat(s.replace("Z", "+00:00")).timestamp()


def assess(root, remote):
    """Wynik porownania z repozytorium. status: current | available | local_newer."""
    changed, missing, same = compare(root, remote["files"])
    status = "current"
    if changed or missing:
        status = "available"
        ts = remote.get("ts") or 0
        newer = []
        for p in changed:
            try:
                if os.path.getmtime(os.path.join(root, *p.split("/"))) > ts + 300:
                    newer.append(p)
            except OSError:
                pass
        if changed and len(newer) == len(changed) and not missing:  # wszystkie rozne pliki sa nowsze niz ostatni commit
            status = "local_newer"
    return {"status": status, "changed": changed, "missing": missing, "same": same}


def can_apply(root):
    """Instalowanie z programu: tylko Windows, folder bez gita (tam wystarczy git pull) i z instalatorem."""
    return (os.name == "nt" and not os.path.isdir(os.path.join(root, ".git"))
            and os.path.isfile(os.path.join(root, "tools", "install.ps1")))


def _session():
    return aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=40), headers={"User-Agent": UA})


async def _json(session, url):
    try:
        async with session.get(url, headers={"Accept": "application/vnd.github+json"}) as r:
            if r.status == 403 and r.headers.get("X-RateLimit-Remaining") == "0":
                raise UpdateError(tr("limit zapytań do GitHub wyczerpany, spróbuj za godzinę"))
            if r.status != 200:
                raise UpdateError(tr("GitHub odpowiedział błędem {code}", code=r.status))
            return await r.json()
    except (aiohttp.ClientError, asyncio.TimeoutError) as e:
        raise UpdateError(tr("brak połączenia z GitHub: {why}", why=e or type(e).__name__))


async def fetch_remote(session, ref=BRANCH):
    """Commit (domyslnie koniec galezi), jego drzewo plikow w zakresie programu i kilka ostatnich opisow zmian."""
    commit = await _json(session, f"{API}/repos/{REPO}/commits/{ref}")
    tree = await _json(session, f"{API}/repos/{REPO}/git/trees/{commit['commit']['tree']['sha']}?recursive=1")
    if tree.get("truncated"):
        raise UpdateError(tr("lista plików z GitHub jest niepełna"))
    files = {e["path"]: e["sha"] for e in tree["tree"] if e.get("type") == "blob" and in_scope(e["path"])}
    if "server.py" not in files:
        raise UpdateError(tr("w repozytorium nie ma plików programu"))
    log = await _json(session, f"{API}/repos/{REPO}/commits?sha={commit['sha']}&per_page=15")
    c = commit["commit"]
    return {"sha": commit["sha"], "date": c["committer"]["date"], "ts": iso_ts(c["committer"]["date"]),
            "message": c["message"].split("\n")[0], "files": files,
            "log": [{"sha": x["sha"][:7], "date": x["commit"]["committer"]["date"][:10], "msg": x["commit"]["message"].split("\n")[0]}
                    for x in log]}


async def check(root, version):
    async with _session() as s:
        remote = await fetch_remote(s)
    res = assess(root, remote)
    res.update({"version": version, "latest": {k: remote[k] for k in ("sha", "date", "message")}, "log": remote["log"],
                "git": os.path.isdir(os.path.join(root, ".git")), "can_apply": can_apply(root), "checked": int(time.time())})
    LAST.clear()
    LAST.update({"sha": remote["sha"], "status": res["status"]})
    return res


def _safe_extract(zf, dest):
    base = os.path.realpath(dest)
    for m in zf.infolist():
        target = os.path.realpath(os.path.join(dest, m.filename))
        if target != base and not target.startswith(base + os.sep):
            raise UpdateError(tr("archiwum zawiera niedozwoloną ścieżkę"))
    zf.extractall(dest)


async def download(sha, dest_dir):
    """Pobiera ZIP commita, rozpakowuje i sprawdza kazdy plik programu wzgledem drzewa tego commita. Zwraca folder zrodlowy."""
    async with _session() as s:
        remote = await fetch_remote(s, sha)
        if remote["sha"] != sha:
            raise UpdateError(tr("GitHub zwrócił inny commit niż sprawdzony"))
        zpath = os.path.join(dest_dir, "update.zip")
        try:
            async with s.get(f"{ZIP_HOST}/{REPO}/zip/{sha}") as r:
                if r.status != 200 or r.url.host not in ALLOWED_HOSTS:
                    raise UpdateError(tr("GitHub odpowiedział błędem {code}", code=r.status))
                size = 0
                with open(zpath, "wb") as f:
                    async for chunk in r.content.iter_chunked(65536):
                        size += len(chunk)
                        if size > MAX_ZIP:
                            raise UpdateError(tr("archiwum jest zbyt duże"))
                        f.write(chunk)
        except (aiohttp.ClientError, asyncio.TimeoutError) as e:
            raise UpdateError(tr("brak połączenia z GitHub: {why}", why=e or type(e).__name__))
    ex = os.path.join(dest_dir, "src")
    with zipfile.ZipFile(zpath) as zf:
        _safe_extract(zf, ex)
    tops = [d for d in os.listdir(ex) if os.path.isdir(os.path.join(ex, d))]
    if len(tops) != 1:
        raise UpdateError(tr("nieoczekiwany układ archiwum"))
    src = os.path.join(ex, tops[0])
    changed, missing, _same = compare(src, remote["files"])  # kazdy plik programu musi byc taki, jak w drzewie tego commita
    if changed or missing:
        raise UpdateError(tr("kontrola sum plików nie powiodła się: {list}", list=", ".join((changed + missing)[:5])))
    if not os.path.isfile(os.path.join(src, "tools", "install.ps1")):
        raise UpdateError(tr("w archiwum nie ma instalatora"))
    return src


HELPER = r"""param([int]$ServerPid, [string]$Src, [string]$Target, [string]$ResultFile, [string]$LogFile, [string]$Sha, [string]$Python, [string]$Work = '', [string]$InstallerArgs = '')
$ErrorActionPreference = 'Continue'
function Log($m) { ('{0} {1}' -f (Get-Date -Format s), $m) | Add-Content -Path $LogFile -Encoding UTF8 }
Log "update to $Sha started"
for ($i = 0; $i -lt 60; $i++) { if (-not (Get-Process -Id $ServerPid -ErrorAction SilentlyContinue)) { break }; Start-Sleep -Seconds 1 }
if (Get-Process -Id $ServerPid -ErrorAction SilentlyContinue) { Log 'server did not exit, stopping it'; Stop-Process -Id $ServerPid -Force -ErrorAction SilentlyContinue; Start-Sleep -Seconds 3 }
$ps = Join-Path $Src 'tools\install.ps1'
$a = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $ps, '-Silent', '-InstallDir', $Target, '-NoLaunch', '-ReuseData', 'inplace')
if ($InstallerArgs) { $a += ($InstallerArgs -split ' ') }
Log ('installer: ' + ($a -join ' '))
& powershell.exe @a 2>&1 | Out-File -FilePath $LogFile -Append -Encoding UTF8
$code = $LASTEXITCODE
Log "installer exit code: $code"
$res = @{ ok = ($code -eq 0); exit = $code; sha = $Sha; at = [int][double]::Parse((Get-Date -UFormat %s)) }
$res | ConvertTo-Json -Compress | Set-Content -Path $ResultFile -Encoding UTF8
if ($Python -and (Test-Path $Python)) { Start-Process -FilePath $Python -ArgumentList 'server.py' -WorkingDirectory $Target -WindowStyle Minimized }
Log 'server started again'
if ($Work -and (Test-Path $Work)) { Start-Sleep -Seconds 2; Remove-Item -Path $Work -Recurse -Force -ErrorAction SilentlyContinue }
"""


async def apply(root, data_dir, sha, extra_args="", force=False):
    """Pobiera wskazany commit, sprawdza go i uruchamia pomocniczy skrypt, ktory po zakonczeniu serwera zainstaluje aktualizacje.
    Zwraca slownik z informacja; wywolujacy konczy prace serwera."""
    if not can_apply(root):
        raise UpdateError(tr("instalowanie z programu jest dostępne tylko w Windows i w folderze bez gita"))
    if not LAST.get("sha") or LAST["sha"] != sha:
        raise UpdateError(tr("najpierw sprawdź aktualizacje"))
    st = LAST.get("status")
    if st == "local_newer" and not force:  # daty plikow zalezą od sposobu rozpakowania ZIP-a, wiec to ostrzezenie, nie zakaz
        raise UpdateError(tr("pliki programu są nowsze niż repozytorium; instalacja nadpisze lokalne zmiany (potwierdź w oknie)"))
    if st not in ("available", "local_newer"):
        raise UpdateError(tr("nie ma aktualizacji do zainstalowania"))
    work = tempfile.mkdtemp(prefix="meshcore-update-")
    try:
        src = await download(sha, work)
    except Exception:
        shutil.rmtree(work, ignore_errors=True)
        raise
    helper = os.path.join(work, "apply_update.ps1")
    with open(helper, "w", encoding="utf-8-sig") as f:
        f.write(HELPER)
    os.makedirs(data_dir, exist_ok=True)
    result_file, log_file = os.path.join(data_dir, "update_result.json"), os.path.join(data_dir, "update.log")
    try:
        os.remove(result_file)
    except OSError:
        pass
    cmd = ["powershell.exe", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", helper, "-ServerPid", str(os.getpid()),
           "-Src", src, "-Target", root, "-ResultFile", result_file, "-LogFile", log_file, "-Sha", sha, "-Python", sys.executable, "-Work", work]
    if extra_args:
        cmd += ["-InstallerArgs", extra_args]
    # ukryta konsola (bez DETACHED_PROCESS: PowerShell bez konsoli potrafi sie po cichu zakonczyc); wczesne bledy skryptu ida do pliku
    flags = 0x00000200 | 0x08000000  # CREATE_NEW_PROCESS_GROUP | CREATE_NO_WINDOW
    boot = open(os.path.join(data_dir, "update_boot.log"), "wb")
    subprocess.Popen(cmd, creationflags=flags, close_fds=True, stdin=subprocess.DEVNULL, stdout=boot, stderr=boot)
    boot.close()
    return {"started": True, "sha": sha}


def last_result(data_dir):
    """Wynik ostatniej aktualizacji (plik zapisuje pomocniczy skrypt) i koncowka logu."""
    out = {}
    try:
        with open(os.path.join(data_dir, "update_result.json"), encoding="utf-8-sig") as f:
            out = json.load(f)
    except (OSError, ValueError):
        return None
    try:
        with open(os.path.join(data_dir, "update.log"), encoding="utf-8-sig", errors="replace") as f:
            out["log_tail"] = f.read().splitlines()[-25:]
    except OSError:
        out["log_tail"] = []
    return out
