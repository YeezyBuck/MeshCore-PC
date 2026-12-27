"""Dostep zdalny na zadanie: tunel Cloudflare uruchamiany z aplikacji + logowanie.

Zasady bezpieczenstwa:
- serwer nadal slucha tylko na 127.0.0.1; tunel (cloudflared) laczy sie lokalnie i wychodzi do Cloudflare,
- zadania przychodzace tunelem (naglowki Cloudflare) wymagaja logowania: haslo (scrypt) + opcjonalnie kod TOTP,
- limit prob logowania, sesje w pamieci (HttpOnly, Secure, SameSite=Strict), automatyczne wylaczenie tunelu,
- zdalnie zablokowane: zarzadzanie dostepem zdalnym, klucz prywatny, przywracanie kopii, parowanie, dodawanie urzadzen.
"""
import asyncio, base64, contextvars, hashlib, hmac, ipaddress, json, os, platform, re, secrets, shutil, struct, subprocess, time
from i18n import tr

IS_REMOTE = contextvars.ContextVar("is_remote", default=False)
CF_HEADERS = ("Cf-Connecting-Ip", "Cf-Ray", "Cdn-Loop", "Cf-Visitor")
CF_API = "https://api.github.com/repos/cloudflare/cloudflared/releases/latest"
CF_REQUIRE_SIG = True  # Windows: podpis Authenticode Cloudflare (testy wylaczaja, bo atrapa pliku nie jest podpisana)
TAILNETS = (ipaddress.ip_network("100.64.0.0/10"), ipaddress.ip_network("fd7a:115c:a1e0::/48"))  # adresy urzadzen w sieci Tailscale

# zawsze zablokowane przez tunel
ALWAYS_BLOCKED = {"backup_restore", "backup_delete", "device_pair", "device_add", "device_remove", "device_update",
                  "devices_scan", "update_apply"}
# dodatkowo zablokowane w trybie "bezpiecznym" (zmiany konfiguracji i operacje niszczace)
SAFE_BLOCKED = {"settings_set", "channel_set", "channel_add", "channels_copy", "contacts_config_set", "node_lookup", "positions_fill", "lookup_setting", "contacts_copy", "contact_remove",
                "rpt_cmd", "rpt_login", "rpt_config_read", "rpt_poll_set", "contact_import", "contact_readd", "node_forget", "channel_restore", "pending_add", "coverage_mark_set", "coverage_exclude", "update_auto_set", "bot_set", "db_prune", "db_compact", "db_config",
                "bot_identity_new", "bot_radio_read", "bot_radio_apply", "bot_radio_restore", "bot_profile_save"}
PUBLIC_PATHS = {"/favicon.svg", "/favicon.ico", "/login", "/static/login.html", "/static/i18n.js", "/static/lang/en.json",
                "/api/auth_login", "/api/auth_info"}


def _b32(n=20):
    return base64.b32encode(secrets.token_bytes(n)).decode().rstrip("=")


def totp(secret, t=None, step=30, digits=6):
    key = base64.b32decode(secret + "=" * (-len(secret) % 8), casefold=True)
    counter = int((t if t is not None else time.time()) // step)
    h = hmac.new(key, struct.pack(">Q", counter), "sha1").digest()
    o = h[-1] & 15
    return f"{(struct.unpack('>I', h[o:o + 4])[0] & 0x7fffffff) % 10 ** digits:0{digits}d}"


def verify_totp(secret, code):
    code = re.sub(r"\D", "", code or "")
    return len(code) == 6 and any(hmac.compare_digest(totp(secret, time.time() + d * 30), code) for d in (-1, 0, 1))


class Remote:
    def __init__(self, base_dir, data_dir, port):
        local = os.path.join(base_dir, "bin", "cloudflared.exe" if os.name == "nt" else "cloudflared")
        self.local_exe = local      # cloudflared w folderze programu (tylko ten program wolno nam usunac)
        self.data_dir = data_dir
        self.exe = local if os.path.exists(local) else shutil.which("cloudflared") or local
        self.path = os.path.join(data_dir, "remote.json")
        self.port = port
        self.cfg = {"pw_salt": "", "pw_hash": "", "totp_secret": "", "totp_enabled": False,
                    "mode": "quick", "token": "", "hostname": "", "auto_stop_min": 120, "safe": True,
                    "ts_allow": False}  # ts_allow: czy wpuszczac zadania z sieci Tailscale (domyslnie nie)
        if os.path.exists(self.path):
            try:
                self.cfg.update(json.load(open(self.path, encoding="utf-8")))
            except Exception:
                pass
        self.sessions = {}      # sid -> wygasniecie
        self.fails = {}         # ip -> (liczba, blokada_do)
        self.global_fails = []  # znaczniki czasu bledow
        self.proc = None
        self.url = None
        self.connected = False
        self.started = None
        self.expires = None
        self.last_log = []
        self.reader = None
        self.timer = None
        self.error = ""

    # ---- zapis (plik tylko lokalnie; zawiera hash hasla, sekret TOTP i token tunelu)
    def save(self):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(self.cfg, f, indent=1)
        try:
            os.chmod(self.path, 0o600)
        except Exception:
            pass

    # ---- haslo
    def has_password(self):
        return bool(self.cfg["pw_hash"])

    def set_password(self, pw):
        if len(pw) < 12:
            raise ValueError(tr("hasło musi mieć co najmniej 12 znaków"))
        salt = secrets.token_bytes(16)
        self.cfg["pw_salt"] = salt.hex()
        self.cfg["pw_hash"] = hashlib.scrypt(pw.encode(), salt=salt, n=2 ** 14, r=8, p=1, dklen=32).hex()
        self.sessions.clear()
        self.save()

    def check_password(self, pw):
        if not self.has_password():
            return False
        h = hashlib.scrypt((pw or "").encode(), salt=bytes.fromhex(self.cfg["pw_salt"]), n=2 ** 14, r=8, p=1, dklen=32)
        return hmac.compare_digest(h.hex(), self.cfg["pw_hash"])

    def set_totp(self, enable):
        if enable:
            self.cfg["totp_secret"] = _b32()
            self.cfg["totp_enabled"] = True
        else:
            self.cfg["totp_secret"] = ""
            self.cfg["totp_enabled"] = False
        self.save()
        return self.cfg["totp_secret"]

    def otpauth_uri(self):
        return f"otpauth://totp/MeshCore%20PC?secret={self.cfg['totp_secret']}&issuer=MeshCore%20PC&digits=6&period=30"

    # ---- logowanie, limity
    def locked(self, ip):
        now = time.time()
        self.global_fails = [t for t in self.global_fails if now - t < 3600]
        if len(self.global_fails) >= 20:
            return int(max(0, self.global_fails[-1] + 1800 - now)) or 1
        n, until = self.fails.get(ip, (0, 0))
        return int(until - now) if until > now else 0

    def login(self, ip, pw, code):
        left = self.locked(ip)
        if left:
            raise PermissionError(tr("zbyt wiele prób; spróbuj za {min} min", min=left // 60 + 1))
        good = self.check_password(pw)
        if good and self.cfg["totp_enabled"]:
            good = verify_totp(self.cfg["totp_secret"], code)
        if not good:
            n, _ = self.fails.get(ip, (0, 0))
            n += 1
            self.fails[ip] = (n, time.time() + 900 if n >= 5 else 0)
            if n >= 5:
                self.fails[ip] = (0, time.time() + 900)
            self.global_fails.append(time.time())
            raise PermissionError(tr("niepoprawne dane logowania"))
        self.fails.pop(ip, None)
        sid = secrets.token_urlsafe(32)
        self.sessions[sid] = time.time() + 8 * 3600
        return sid

    def valid_session(self, sid):
        exp = self.sessions.get(sid or "")
        if not exp:
            return False
        if exp < time.time():
            self.sessions.pop(sid, None)
            return False
        return True

    # ---- rozpoznanie zrodla zadania
    @staticmethod
    def source(request):
        """'local' (ten komputer), 'lan' (inny adres w sieci lokalnej), 'cloudflare' (tunel), 'tailscale' (prywatna siec Tailscale)
        albo 'proxy' (inny posrednik z X-Forwarded-For). Adres bierzemy z gniazda, naglowki moga tylko PODNIESC rygor
        (ktos, kto doda je sam, dostaje zadanie traktowane jak zdalne, nie lokalne)."""
        h = request.headers
        if any(k in h for k in CF_HEADERS):
            return "cloudflare"
        loop, tail = True, False
        try:
            ip = ipaddress.ip_address((request.remote or "127.0.0.1").split("%")[0])
            if ip.version == 6 and ip.ipv4_mapped:
                ip = ip.ipv4_mapped
            loop = ip.is_loopback
            tail = any(ip in n for n in TAILNETS)
        except ValueError:
            loop = False
        if "Tailscale-User-Login" in h or "Tailscale-User-Name" in h or (tail and not loop):
            return "tailscale"  # przez `tailscale serve` (z 127.0.0.1, z naglowkami Tailscale) albo prosto po adresie Tailscale
        if "X-Forwarded-For" in h:
            return "proxy"
        return "local" if loop else "lan"

    @staticmethod
    def is_remote_request(request):
        """Zadanie spoza tego komputera i spoza zwyklej sieci lokalnej (tunel, Tailscale, posrednik)."""
        return Remote.source(request) in ("cloudflare", "tailscale", "proxy")

    @staticmethod
    def client_ip(request):
        h = request.headers
        return (h.get("Cf-Connecting-Ip") or h.get("X-Forwarded-For", "").split(",")[0].strip() or h.get("Tailscale-User-Login")
                or (request.remote or "?"))

    def op_allowed(self, op):
        if op.startswith("remote_") or op in ALWAYS_BLOCKED:
            return False
        if self.cfg["safe"] and op in SAFE_BLOCKED:
            return False
        return True

    # ---- tunel
    def installed(self):
        return os.path.exists(self.exe)

    # ---- instalowanie i usuwanie cloudflared z poziomu programu (bez uprawnien administratora: plik w folderze bin/)
    def marker(self, name):
        return os.path.join(self.data_dir, ".installed_by_meshcore." + name)

    def cf_local(self):
        return os.path.exists(self.local_exe)

    async def cf_install(self):
        if self.active():
            raise ValueError(tr("najpierw wyłącz tunel"))
        if self.cf_local():
            raise ValueError(tr("cloudflared jest już w folderze programu"))
        m = platform.machine().lower()
        if os.name == "nt":
            name = "cloudflared-windows-amd64.exe"
        else:
            arch = {"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(m) or ("arm" if m.startswith("arm") else None)
            name = f"cloudflared-linux-{arch}" if arch else None
        if not name:
            raise ValueError(tr("brak wersji cloudflared dla tej platformy ({m}): pobierz ręcznie do folderu bin", m=m))
        import aiohttp
        bindir = os.path.dirname(self.local_exe)
        os.makedirs(bindir, exist_ok=True)
        tmp = os.path.join(bindir, "cloudflared.part" + (".exe" if os.name == "nt" else ""))
        h = hashlib.sha256()
        try:
            async with aiohttp.ClientSession(headers={"User-Agent": "MeshCorePC"}, timeout=aiohttp.ClientTimeout(total=300)) as s:
                async with s.get(CF_API) as r:
                    if r.status != 200:
                        raise ValueError(tr("GitHub nie odpowiedział poprawnie (kod {code})", code=r.status))
                    rel = await r.json()
                asset = next((a for a in rel.get("assets", []) if a.get("name") == name), None)
                if not asset:
                    raise ValueError(tr("nie znalazłem pliku {name} w najnowszym wydaniu", name=name))
                mm = re.match(r"^sha256:([0-9a-fA-F]{64})$", str(asset.get("digest") or ""))
                if not mm:
                    raise ValueError(tr("GitHub nie podał sumy kontrolnej pliku: nie instaluję cloudflared"))
                async with s.get(asset["browser_download_url"]) as r:
                    if r.status != 200:
                        raise ValueError(tr("pobieranie nie powiodło się (kod {code})", code=r.status))
                    with open(tmp, "wb") as f:
                        async for chunk in r.content.iter_chunked(1 << 16):
                            h.update(chunk)
                            f.write(chunk)
            if h.hexdigest().upper() != mm.group(1).upper():
                raise ValueError(tr("suma kontrolna cloudflared się nie zgadza: nie instaluję go"))
            if os.name == "nt":
                if CF_REQUIRE_SIG:
                    p = await asyncio.create_subprocess_exec("powershell", "-NoProfile", "-Command",
                        f"$s = Get-AuthenticodeSignature -LiteralPath '{tmp}'; $s.Status; $s.SignerCertificate.Subject",
                        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
                    out, _ = await asyncio.wait_for(p.communicate(), 60)
                    lines = out.decode("utf-8", "replace").splitlines()
                    if len(lines) < 2 or lines[0].strip() != "Valid" or "Cloudflare" not in lines[1]:
                        raise ValueError(tr("podpis cloudflared jest nieprawidłowy: nie instaluję go"))
            else:
                os.chmod(tmp, 0o755)
                p = await asyncio.create_subprocess_exec(tmp, "--version", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
                await asyncio.wait_for(p.communicate(), 20)
                if p.returncode != 0:
                    raise ValueError(tr("pobrany cloudflared się nie uruchamia: nie instaluję go"))
            os.replace(tmp, self.local_exe)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass
        open(self.marker("cloudflared"), "w").write("1")
        self.exe = self.local_exe
        return str(rel.get("tag_name") or "")

    async def cf_remove(self):
        if self.active():
            raise ValueError(tr("najpierw wyłącz tunel"))
        if not self.cf_local():
            raise ValueError(tr("w folderze programu nie ma cloudflared (ten w systemie zostaje)"))
        os.remove(self.local_exe)
        self.cfg["token"] = ""
        self.save()
        try:
            os.remove(self.marker("cloudflared"))
        except OSError:
            pass
        self.exe = shutil.which("cloudflared") or self.local_exe

    def active(self):
        return self.proc is not None and self.proc.returncode is None

    async def start(self):
        if self.active():
            raise ValueError(tr("tunel już działa"))
        if not self.installed():
            raise ValueError(tr("brak programu cloudflared (wrzuć go do folderu bin albo zainstaluj w systemie)"))
        if not self.has_password():
            raise ValueError(tr("najpierw ustaw hasło dostępu zdalnego"))
        mode = self.cfg["mode"]
        env = dict(os.environ)
        if mode == "named":
            if not self.cfg["token"] or not self.cfg["hostname"]:
                raise ValueError(tr("tryb z kontem Cloudflare wymaga tokenu tunelu i nazwy hosta"))
            env["TUNNEL_TOKEN"] = self.cfg["token"]
            args = [self.exe, "tunnel", "--no-autoupdate", "run"]
        else:
            args = [self.exe, "tunnel", "--no-autoupdate", "--url", f"http://127.0.0.1:{self.port}"]
        self.url, self.connected, self.error, self.last_log = None, False, "", []
        flags = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        self.proc = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.PIPE,
                                                         stderr=asyncio.subprocess.STDOUT, env=env, creationflags=flags)
        self.reader = asyncio.create_task(self._read())
        for _ in range(80):  # do 40 s
            await asyncio.sleep(0.5)
            if self.proc.returncode is not None:
                break
            if (mode == "quick" and self.url) or (mode == "named" and self.connected):
                break
        if mode == "named" and self.connected:
            self.url = "https://" + self.cfg["hostname"].replace("https://", "").strip("/")
        if not self.url or not self.active():
            err = self.error or tr("tunel się nie uruchomił: {log}", log=" | ".join(self.last_log[-3:]))
            await self.stop()
            raise ValueError(err)
        self.started = time.time()
        mins = int(self.cfg.get("auto_stop_min") or 0)
        self.expires = self.started + mins * 60 if mins > 0 else None
        if mins > 0:
            self.timer = asyncio.create_task(self._auto_stop(mins * 60))

    async def _read(self):
        try:
            while self.proc and self.proc.stdout:
                line = await self.proc.stdout.readline()
                if not line:
                    break
                t = line.decode("utf-8", "replace").strip()
                self.last_log.append(t[:300])
                self.last_log = self.last_log[-30:]
                m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", t)
                if m:
                    self.url = m.group(0)
                if "Registered tunnel connection" in t or "Connection " in t and "registered" in t:
                    self.connected = True
                if re.search(r"error|failed", t, re.I) and not self.error and "retrying" not in t.lower():
                    self.error = t[-200:]
        except Exception:
            pass

    async def _auto_stop(self, secs):
        await asyncio.sleep(secs)
        await self.stop()

    async def stop(self):
        if self.timer:
            self.timer.cancel()
            self.timer = None
        p, self.proc = self.proc, None
        if p and p.returncode is None:
            try:
                p.terminate()
                await asyncio.wait_for(p.wait(), 5)
            except Exception:
                try:
                    p.kill()
                except Exception:
                    pass
        self.url, self.connected, self.started, self.expires = None, False, None, None
        self.sessions.clear()  # wylaczenie tunelu konczy wszystkie sesje zdalne

    def status(self):
        return {"active": self.active(), "mode": self.cfg["mode"], "url": self.url, "started": self.started,
                "expires": self.expires, "has_password": self.has_password(), "totp": self.cfg["totp_enabled"],
                "safe": self.cfg["safe"], "installed": self.installed(), "sessions": len(self.sessions),
                "hostname": self.cfg["hostname"], "has_token": bool(self.cfg["token"]),
                "auto_stop_min": self.cfg["auto_stop_min"], "error": self.error, "log": self.last_log[-6:],
                "ts_allow": bool(self.cfg.get("ts_allow")), "cf_local": self.cf_local(), "cf_marker": os.path.exists(self.marker("cloudflared")),
                "platform": "windows" if os.name == "nt" else "linux"}


# ---------------------------------------------------------------- Tailscale (prywatna siec; polecenia programu `tailscale`)
def ts_exe():
    p = shutil.which("tailscale")
    if p:
        return p
    for c in (r"C:\Program Files\Tailscale\tailscale.exe", r"C:\Program Files (x86)\Tailscale\tailscale.exe",
              "/usr/bin/tailscale", "/usr/local/bin/tailscale", "/Applications/Tailscale.app/Contents/MacOS/Tailscale"):
        if os.path.exists(c):
            return c
    return None


async def ts_run(args, timeout=12):
    """Uruchamia `tailscale ...`; zwraca (kod, stdout, stderr). Po limicie czasu (np. czekanie na zgode w panelu) konczy proces."""
    exe = ts_exe()
    if not exe:
        return 127, "", "tailscale: not installed"
    p = await asyncio.create_subprocess_exec(exe, *args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
                                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        out, err = await asyncio.wait_for(p.communicate(), timeout)
    except asyncio.TimeoutError:
        try:
            p.kill()
        except Exception:
            pass
        return 124, "", tr("polecenie tailscale nie odpowiedziało w {s} s (może czekać na zgodę w panelu Tailscale)", s=timeout)
    return p.returncode, out.decode("utf-8", "replace"), err.decode("utf-8", "replace")


def ts_serve_active(serve_json, port):
    """Czy `tailscale serve` kieruje HTTPS na nasz port (127.0.0.1:port)."""
    try:
        web = (serve_json or {}).get("Web") or {}
        for host, v in web.items():
            for hd in (v.get("Handlers") or {}).values():
                px = str(hd.get("Proxy") or "")
                if px.rstrip("/").endswith(":" + str(port)) and ("127.0.0.1" in px or "localhost" in px):
                    return host
    except Exception:
        pass
    return None


async def ts_status(port, lan_bind):
    exe = ts_exe()
    out = {"installed": bool(exe), "state": "", "logged_in": False, "dns": "", "ip": "", "auth_url": "", "error": "",
           "https_url": "", "direct_url": ""}
    if not exe:
        return out
    rc, so, se = await ts_run(["status", "--json"], 8)
    if rc != 0 and not so.strip():
        out["error"] = (se or so).strip()[:240]
        out["state"] = "Stopped"
        return out
    try:
        j = json.loads(so)
    except ValueError:
        out["error"] = (se or so).strip()[:240]
        return out
    out["state"] = str(j.get("BackendState") or "")
    me = j.get("Self") or {}
    out["dns"] = str(me.get("DNSName") or "").rstrip(".")
    ips = me.get("TailscaleIPs") or j.get("TailscaleIPs") or []
    out["ip"] = next((i for i in ips if ":" not in i), ips[0] if ips else "")
    out["logged_in"] = out["state"] == "Running"
    out["auth_url"] = str(j.get("AuthURL") or "")
    if out["logged_in"]:
        if lan_bind and out["ip"]:
            out["direct_url"] = f"http://{out['ip']}:{port}"
        rc2, so2, _ = await ts_run(["serve", "status", "--json"], 8)
        if rc2 == 0:
            try:
                host = ts_serve_active(json.loads(so2 or "{}"), port)
            except ValueError:
                host = None
            if host:
                out["https_url"] = "https://" + host.split(":")[0] + ("" if host.endswith(":443") or ":" not in host else ":" + host.split(":")[1]) + "/"
    return out


async def ts_set_https(port, on):
    """Wlacza albo wylacza `tailscale serve` (HTTPS w sieci Tailscale -> 127.0.0.1:port). Zwraca komunikat programu."""
    args = ["serve", "--bg", "--https=443", f"http://127.0.0.1:{port}"] if on else ["serve", "--https=443", "off"]
    rc, so, se = await ts_run(args, 20)
    msg = (so + "\n" + se).strip()
    if rc != 0 and not on and "not" in msg.lower() and "serv" in msg.lower():
        return ""  # juz wylaczone
    if rc != 0:
        raise ValueError(msg[:400] or tr("polecenie tailscale zakończyło się błędem"))
    return msg[:400]


async def ts_install(rem):
    """Windows: `winget install Tailscale.Tailscale` (Windows sam pokaze zgode administratora). Linux: wymaga roota, wiec tylko instrukcja."""
    if os.name != "nt":
        raise ValueError(tr("na Linuksie instalacja Tailscale wymaga roota: uruchom w terminalu na tym komputerze  ./install.sh --remote-only --remote tailscale  (na serwerze dodaj --server)"))
    if ts_exe():
        raise ValueError(tr("Tailscale jest już zainstalowany"))
    wg = shutil.which("winget")
    if not wg:
        raise ValueError(tr("brak winget: pobierz Tailscale ze strony https://tailscale.com/download/windows"))
    p = await asyncio.create_subprocess_exec(wg, "install", "--id", "Tailscale.Tailscale", "-e", "--accept-source-agreements", "--accept-package-agreements",
                                             stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        out, _ = await asyncio.wait_for(p.communicate(), 600)
    except asyncio.TimeoutError:
        p.kill()
        raise ValueError(tr("instalacja trwa zbyt długo (może czeka na zgodę administratora na pulpicie)"))
    if not ts_exe():
        raise ValueError((out.decode("utf-8", "replace").strip()[-300:]) or tr("instalacja Tailscale nie powiodła się"))
    open(rem.marker("tailscale"), "w").write("1")
    return tr("Tailscale zainstalowany: zaloguj się w jego aplikacji (ikona przy zegarze)")


async def ts_remove(rem, port, uninstall):
    """Odlacza Tailscale od programu (dostep wylaczony, serve zdjety). Samego programu Tailscale odinstalowuje tylko wtedy,
    gdy to MY go zainstalowalismy (znacznik) i tylko na Windowsie; na Linuksie podaje polecenie (wymaga roota)."""
    rem.cfg["ts_allow"] = False
    rem.save()
    if ts_exe():
        await ts_run(["serve", "--https=443", "off"], 10)
    if not uninstall:
        return tr("Tailscale odłączony od programu (dostęp wyłączony)")
    if not os.path.exists(rem.marker("tailscale")):
        raise ValueError(tr("Tailscale nie został zainstalowany przez ten program, więc go nie odinstaluję (odłączyłem go tylko od programu)"))
    if os.name != "nt":
        return tr("Odłączony. Odinstalowanie wymaga roota: uruchom w terminalu  sudo apt remove tailscale")
    wg = shutil.which("winget")
    if not wg or not ts_exe():
        return tr("Odłączony. Odinstaluj Tailscale w Ustawienia → Aplikacje")
    await ts_run(["logout"], 10)
    p = await asyncio.create_subprocess_exec(wg, "uninstall", "--id", "Tailscale.Tailscale", "-e", stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.STDOUT,
                                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    try:
        await asyncio.wait_for(p.communicate(), 300)
    except asyncio.TimeoutError:
        p.kill()
    if ts_exe():
        return tr("Odłączony, ale nie udało się odinstalować Tailscale: zrób to w Ustawienia → Aplikacje")
    try:
        os.remove(rem.marker("tailscale"))
    except OSError:
        pass
    return tr("Tailscale odinstalowany")
