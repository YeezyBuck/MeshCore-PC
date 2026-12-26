"""Dostep zdalny na zadanie: tunel Cloudflare uruchamiany z aplikacji + logowanie.

Zasady bezpieczenstwa:
- serwer nadal slucha tylko na 127.0.0.1; tunel (cloudflared) laczy sie lokalnie i wychodzi do Cloudflare,
- zadania przychodzace tunelem (naglowki Cloudflare) wymagaja logowania: haslo (scrypt) + opcjonalnie kod TOTP,
- limit prob logowania, sesje w pamieci (HttpOnly, Secure, SameSite=Strict), automatyczne wylaczenie tunelu,
- zdalnie zablokowane: zarzadzanie dostepem zdalnym, klucz prywatny, przywracanie kopii, parowanie, dodawanie urzadzen.
"""
import asyncio, base64, contextvars, hashlib, hmac, json, os, re, secrets, shutil, struct, subprocess, time
from i18n import tr

IS_REMOTE = contextvars.ContextVar("is_remote", default=False)

# zawsze zablokowane przez tunel
ALWAYS_BLOCKED = {"backup_restore", "backup_delete", "device_pair", "device_add", "device_remove", "device_update",
                  "devices_scan", "update_apply"}
# dodatkowo zablokowane w trybie "bezpiecznym" (zmiany konfiguracji i operacje niszczace)
SAFE_BLOCKED = {"settings_set", "channel_set", "channel_add", "channels_copy", "contacts_config_set", "node_lookup", "positions_fill", "lookup_setting", "contacts_copy", "contact_remove",
                "rpt_cmd", "rpt_login", "rpt_config_read", "rpt_poll_set", "contact_import", "contact_readd", "node_forget", "channel_restore", "pending_add", "coverage_mark_set", "coverage_exclude", "update_auto_set", "bot_set",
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
        self.exe = local if os.path.exists(local) else shutil.which("cloudflared") or local
        self.path = os.path.join(data_dir, "remote.json")
        self.port = port
        self.cfg = {"pw_salt": "", "pw_hash": "", "totp_secret": "", "totp_enabled": False,
                    "mode": "quick", "token": "", "hostname": "", "auto_stop_min": 120, "safe": True}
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

    # ---- rozpoznanie zadania z tunelu
    @staticmethod
    def is_remote_request(request):
        h = request.headers
        return any(k in h for k in ("Cf-Connecting-Ip", "Cf-Ray", "Cdn-Loop", "X-Forwarded-For", "Cf-Visitor"))

    @staticmethod
    def client_ip(request):
        return request.headers.get("Cf-Connecting-Ip") or request.headers.get("X-Forwarded-For", "?").split(",")[0].strip()

    def op_allowed(self, op):
        if op.startswith("remote_") or op in ALWAYS_BLOCKED:
            return False
        if self.cfg["safe"] and op in SAFE_BLOCKED:
            return False
        return True

    # ---- tunel
    def installed(self):
        return os.path.exists(self.exe)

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
                "auto_stop_min": self.cfg["auto_stop_min"], "error": self.error, "log": self.last_log[-6:]}
