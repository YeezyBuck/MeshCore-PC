"""Testy zabezpieczen dostepu zdalnego (bez internetu, bez urzadzen BLE).

Uruchamia odizolowana instancje serwera (wlasny katalog danych w %TEMP%, port 8799, brak urzadzen),
udaje tunel atrapa procesu i wysyla zadania z naglowkami Cloudflare.
    venv\\Scripts\\python.exe selftest_remote.py
"""
import asyncio, json, os, sys, tempfile, time

TMP = tempfile.mkdtemp(prefix="mc_remote_test_")
os.environ["MESHCORE_DATA"] = TMP
os.environ["MESHCORE_PORT"] = "8799"
json.dump({"devices": [], "rpt_poll": []}, open(os.path.join(TMP, "config.json"), "w"))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import aiohttp
from aiohttp import web
import server
import remote

server.CFG["devices"] = []
BASE = "http://127.0.0.1:8799"
results = []


def rec(name, cond, detail=""):
    results.append((name, bool(cond), str(detail)[:140]))


def H(ip="203.0.113.7", **kw):
    h = {"Cf-Connecting-Ip": ip, "Content-Type": "application/json"}
    h.update(kw)
    return h


async def post(s, op, body=None, headers=None):
    async with s.post(f"{BASE}/api/{op}", json=body or {}, headers=headers or {}) as r:
        txt = await r.text()
        try:
            j = json.loads(txt)
        except Exception:
            j = {}
        return r.status, j, r


async def main():
    runner = web.AppRunner(server.make_app())
    await runner.setup()
    await web.TCPSite(runner, "127.0.0.1", 8799).start()
    R = server.REMOTE
    PW = "to-jest-dlugie-haslo-123"
    async with aiohttp.ClientSession() as s:
        # --- tunel wylaczony
        st, j, _ = await post(s, "state", headers=H())
        rec("tunel wylaczony: zadanie z zewnatrz odrzucone (403)", st == 403, f"{st} {j.get('error')}")
        st, j, _ = await post(s, "state")
        rec("lokalnie bez logowania dziala", st == 200 and j.get("ok"), st)

        # --- start wymaga hasla
        st, j, _ = await post(s, "remote_start")
        rec("start tunelu bez hasla odmowa", not j.get("ok") and "hasło" in j.get("error", ""), j.get("error"))
        st, j, _ = await post(s, "remote_set_password", {"password": "krotkie"})
        rec("haslo krotsze niz 12 znakow odrzucone", not j.get("ok"), j.get("error"))
        st, j, _ = await post(s, "remote_set_password", {"password": PW})
        rec("ustawienie hasla lokalnie", j.get("ok"), j)
        txt = open(os.path.join(TMP, "remote.json"), encoding="utf-8").read()
        rec("haslo nie jest zapisane jawnie", PW not in txt and "pw_hash" in txt)

        # --- atrapa tunelu
        R.proc = await asyncio.create_subprocess_exec(sys.executable, "-c", "import time; time.sleep(600)")
        rec("atrapa tunelu aktywna", R.active())

        # --- bez sesji
        st, j, _ = await post(s, "state", headers=H())
        rec("bez sesji: API zwraca 401", st == 401 and j.get("login"), st)
        async with s.get(BASE + "/", headers={"Cf-Connecting-Ip": "203.0.113.7"}, allow_redirects=False) as r:
            rec("bez sesji: strona glowna przekierowuje na /login", r.status == 302 and r.headers.get("Location") == "/login", f"{r.status} {r.headers.get('Location')}")
        async with s.get(BASE + "/static/index.html", headers={"Cf-Connecting-Ip": "203.0.113.7"}, allow_redirects=False) as r:
            rec("bez sesji: /static/index.html niedostepne", r.status == 302, r.status)
        async with s.get(BASE + "/login", headers={"Cf-Connecting-Ip": "203.0.113.7"}) as r:
            body = await r.text()
            rec("strona logowania publiczna", r.status == 200 and "Zaloguj" in body, r.status)
            rec("naglowki bezpieczenstwa", "Content-Security-Policy" in r.headers and r.headers.get("X-Frame-Options") == "DENY" and r.headers.get("Cache-Control") == "no-store", dict(list(r.headers.items())[:0]))
        try:
            async with s.ws_connect("ws://127.0.0.1:8799/ws", headers={"Cf-Connecting-Ip": "203.0.113.7"}) as ws:
                rec("bez sesji: WebSocket odrzucony", False, "polaczono")
        except aiohttp.WSServerHandshakeError as e:
            rec("bez sesji: WebSocket odrzucony", e.status == 401, e.status)

        # --- logowanie i limity
        st, j, _ = await post(s, "auth_login", {"password": "zle-haslo"}, H("198.51.100.1"))
        rec("zle haslo: 401", st == 401, j.get("error"))
        for _ in range(4):
            await post(s, "auth_login", {"password": "zle-haslo"}, H("198.51.100.1"))
        st, j, _ = await post(s, "auth_login", {"password": PW}, H("198.51.100.1"))
        rec("po 5 blednych probach adres jest blokowany (nawet dobre haslo)", st == 401 and "prób" in j.get("error", ""), j.get("error"))
        t0 = time.time()
        st, j, r = await post(s, "auth_login", {"password": PW}, H("198.51.100.2"))
        sid = r.cookies.get("mc_sid")
        rec("dobre haslo z innego adresu: logowanie ok", st == 200 and j.get("ok") and sid is not None, st)
        if sid:
            rec("ciasteczko HttpOnly+Secure+SameSite=Strict", sid["httponly"] and sid["secure"] and sid["samesite"].lower() == "strict", dict(sid))
        cookie = {"Cookie": f"mc_sid={sid.value}"} if sid else {}

        # --- z sesja
        st, j, _ = await post(s, "state", headers=H("198.51.100.2", **cookie))
        rec("z sesja: API dziala", st == 200 and j.get("ok"), st)
        for op in ("settings_set", "channel_set", "channel_add", "contacts_config_set", "node_lookup", "positions_fill", "lookup_setting", "rpt_cmd", "contact_remove", "contacts_copy", "contact_readd", "node_forget", "db_prune", "db_compact", "db_config"):
            st, j, _ = await post(s, op, {}, H("198.51.100.2", **cookie))
            rec(f"tryb bezpieczny: {op} zablokowane", st == 403, st)
        for op in ("backup_restore", "backup_delete", "device_pair", "device_add", "device_remove", "update_apply", "remote_status",
                   "remote_start", "remote_stop", "remote_set_password", "remote_config", "remote_totp"):
            st, j, _ = await post(s, op, {}, H("198.51.100.2", **cookie))
            rec(f"zawsze zablokowane zdalnie: {op}", st == 403, st)
        st, j, _ = await post(s, "backup_create", {"include_key": True}, H("198.51.100.2", **cookie))
        rec("kopia z kluczem prywatnym zablokowana zdalnie", not j.get("ok") and "prywatnym" in j.get("error", ""), j.get("error"))
        st, j, _ = await post(s, "contacts", {"device": "x"}, H("198.51.100.2", **cookie))
        rec("dozwolona operacja dociera do obslugi (blad urzadzenia, nie 403)", st == 200 and not j.get("ok"), j.get("error"))

        # --- CSRF
        st, j, _ = await post(s, "state", headers=H("198.51.100.2", Origin="https://zlosliwa.example", **cookie))
        rec("obce Origin odrzucone", st == 403, st)
        async with s.post(f"{BASE}/api/state", data="x=1", headers={"Cf-Connecting-Ip": "198.51.100.2", "Content-Type": "text/plain", **cookie}) as r:
            rec("zadanie nie-JSON odrzucone (415)", r.status == 415, r.status)

        # --- tryb rozszerzony
        await post(s, "remote_config", {"safe": False})
        st, j, _ = await post(s, "settings_set", {"device": "x", "settings": {}}, H("198.51.100.2", **cookie))
        rec("tryb rozszerzony: settings_set dociera do obslugi", st == 200, st)
        st, j, _ = await post(s, "backup_restore", {}, H("198.51.100.2", **cookie))
        rec("tryb rozszerzony: przywracanie nadal zablokowane", st == 403, st)
        await post(s, "remote_config", {"safe": True})

        # --- TOTP
        st, j, _ = await post(s, "remote_totp", {"enable": True})
        secret = j["data"]["secret"]
        rec("TOTP wlaczony, QR wygenerowany", j.get("ok") and "<svg" in j["data"]["svg"] and secret)
        st, j, _ = await post(s, "auth_login", {"password": PW}, H("198.51.100.3"))
        rec("TOTP: samo haslo nie wystarcza", st == 401, j.get("error"))
        st, j, r = await post(s, "auth_login", {"password": PW, "code": remote.totp(secret)}, H("198.51.100.4"))
        rec("TOTP: haslo + poprawny kod loguje", st == 200 and j.get("ok"), j.get("error"))
        rec("TOTP: zgodnosc z RFC 6238 (wektor testowy)", remote.totp("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59, 30, 8) == "94287082", remote.totp("GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ", 59, 30, 8))
        await post(s, "remote_totp", {"enable": False})

        # --- Tailscale: klasyfikacja zrodla zadania (adres z gniazda, naglowki tylko podnosza rygor)
        class Rq:
            def __init__(self, remote, **hd):
                self.remote, self.headers = remote, hd
        src = remote.Remote.source
        rec("zrodlo: 127.0.0.1 bez naglowkow = local", src(Rq("127.0.0.1")) == "local")
        rec("zrodlo: adres sieci lokalnej = lan", src(Rq("192.168.100.5")) == "lan")
        rec("zrodlo: adres Tailscale (100.64/10) = tailscale", src(Rq("100.101.102.103")) == "tailscale")
        rec("zrodlo: adres Tailscale IPv6 = tailscale", src(Rq("fd7a:115c:a1e0::1")) == "tailscale")
        rec("zrodlo: adres Tailscale zmapowany z IPv4 = tailscale", src(Rq("::ffff:100.64.0.1")) == "tailscale")
        rec("zrodlo: 100.63.x to NIE Tailscale", src(Rq("100.63.255.255")) == "lan")
        rec("zrodlo: `tailscale serve` (127.0.0.1 + naglowki Tailscale) = tailscale", src(Rq("127.0.0.1", **{"Tailscale-User-Login": "a@b"})) == "tailscale")
        rec("zrodlo: naglowki Cloudflare = cloudflare", src(Rq("127.0.0.1", **{"Cf-Connecting-Ip": "1.2.3.4"})) == "cloudflare")
        rec("zrodlo: inny posrednik (X-Forwarded-For) = proxy", src(Rq("127.0.0.1", **{"X-Forwarded-For": "1.2.3.4"})) == "proxy")
        rec("zrodlo: naglowek podszywajacy sie nie obniza rygoru (lan + Cloudflare = cloudflare)", src(Rq("192.168.1.2", **{"Cf-Ray": "x"})) == "cloudflare")

        # --- Tailscale: bramka, logowanie, blokady
        T = {"Tailscale-User-Login": "jurek@example.com", "Content-Type": "application/json"}
        st, j, _ = await post(s, "state", headers=T)
        rec("Tailscale wylaczony (domyslnie): zadanie odrzucone", st == 403 and "Tailscale" in j.get("error", ""), f"{st} {j.get('error')}")
        st, j, _ = await post(s, "remote_ts_config", {"allow": True}, T)
        rec("zdalnie nie da sie wlaczyc Tailscale", st == 403, st)
        st, j, _ = await post(s, "remote_ts_config", {"allow": True})
        rec("lokalnie: wlaczenie dostepu przez Tailscale", j.get("ok") and j["data"]["allow"] is True, j)
        st, j, _ = await post(s, "state", headers=T)
        rec("Tailscale wlaczony, bez sesji: 401", st == 401 and j.get("login"), st)
        st, j, r = await post(s, "auth_login", {"password": "zle-haslo"}, T)
        rec("Tailscale: zle haslo 401", st == 401, st)
        st, j, r = await post(s, "auth_login", {"password": PW}, T)
        sid_t = r.cookies.get("mc_sid")
        rec("Tailscale: logowanie haslem", st == 200 and j.get("ok") and sid_t is not None, st)
        if sid_t:
            rec("Tailscale po zwyklym http: ciasteczko bez Secure (inaczej przegladarka go nie zapisze)", sid_t["httponly"] and not sid_t["secure"] and sid_t["samesite"].lower() == "strict", dict(sid_t))
        ckT = {"Cookie": f"mc_sid={sid_t.value}"} if sid_t else {}
        st, j, _ = await post(s, "state", headers=dict(T, **ckT))
        rec("Tailscale z sesja: API dziala", st == 200 and j.get("ok"), st)
        for op in ("settings_set", "channel_set", "rpt_cmd", "backup_restore", "device_add", "remote_status", "remote_ts_config", "remote_ts_status"):
            st, j, _ = await post(s, op, {}, dict(T, **ckT))
            rec(f"Tailscale: {op} zablokowane", st == 403, st)
        st, j, r2 = await post(s, "auth_login", {"password": PW}, dict(T, **{"X-Forwarded-Proto": "https"}))
        sid_s = r2.cookies.get("mc_sid")
        rec("`tailscale serve` (HTTPS): ciasteczko Secure", sid_s is not None and sid_s["secure"], dict(sid_s) if sid_s else None)
        st, j, _ = await post(s, "remote_ts_config", {"allow": False})
        st, j, _ = await post(s, "state", headers=dict(T, **ckT))
        rec("po wylaczeniu Tailscale stara sesja nie wpuszcza", st == 403, st)
        st, j, _ = await post(s, "state", headers=H("198.51.100.2", **cookie))
        rec("wylaczenie Tailscale nie rusza tunelu Cloudflare", st == 200, st)

        # --- Tailscale: program `tailscale` (atrapa) -> status i `serve`
        fake_dir = os.path.join(TMP, "fakebin"); os.makedirs(fake_dir, exist_ok=True)
        log_f = os.path.join(TMP, "ts_calls.txt")
        py_f = os.path.join(fake_dir, "fake_ts.py")
        open(py_f, "w", encoding="utf-8").write(
            "import json, os, sys\n"
            "a = sys.argv[1:]\n"
            "open(%r, 'a').write(' '.join(a) + '\\n')\n"
            "st = os.environ.get('FAKE_TS_STATE', 'Running')\n"
            "if a[:2] == ['status', '--json']:\n"
            "    print(json.dumps({'BackendState': st, 'AuthURL': 'https://login.tailscale.com/a/abc' if st == 'NeedsLogin' else '',"
            " 'Self': {'DNSName': 'mc.tail1234.ts.net.', 'TailscaleIPs': ['100.101.102.103', 'fd7a:115c:a1e0::1']}}))\n"
            "elif a[:3] == ['serve', 'status', '--json']:\n"
            "    print(json.dumps({'Web': {'mc.tail1234.ts.net:443': {'Handlers': {'/': {'Proxy': 'http://127.0.0.1:8799'}}}}}) if os.environ.get('FAKE_TS_SERVE', '1') == '1' else '{}')\n" % log_f)
        if os.name == "nt":
            open(os.path.join(fake_dir, "tailscale.cmd"), "w").write(f'@echo off\r\n"{sys.executable}" "{py_f}" %*\r\n')
        else:
            p_ = os.path.join(fake_dir, "tailscale"); open(p_, "w").write(f'#!/bin/sh\nexec "{sys.executable}" "{py_f}" "$@"\n'); os.chmod(p_, 0o755)
        old_path = os.environ["PATH"]; os.environ["PATH"] = fake_dir + os.pathsep + old_path
        try:
            st, j, _ = await post(s, "remote_ts_status")
            d = j.get("data") or {}
            rec("ts status: zainstalowany i polaczony", j.get("ok") and d.get("installed") and d.get("logged_in") and d.get("state") == "Running", j)
            rec("ts status: nazwa i adres w sieci Tailscale", d.get("dns") == "mc.tail1234.ts.net" and d.get("ip") == "100.101.102.103", d)
            rec("ts status: HTTPS wlaczone (serve kieruje na nasz port)", d.get("https_url") == "https://mc.tail1234.ts.net/", d.get("https_url"))
            rec("ts status: bez nasluchu poza komputerem nie ma adresu bezposredniego", d.get("direct_url") == "", d.get("direct_url"))
            os.environ["FAKE_TS_SERVE"] = "0"
            st, j, _ = await post(s, "remote_ts_status")
            rec("ts status: serve nieaktywne -> brak adresu HTTPS", (j.get("data") or {}).get("https_url") == "", j)
            os.environ["FAKE_TS_STATE"] = "NeedsLogin"
            st, j, _ = await post(s, "remote_ts_status")
            d = j.get("data") or {}
            rec("ts status: wymaga logowania -> link do zalogowania", d.get("logged_in") is False and "login.tailscale.com" in d.get("auth_url", ""), d)
            os.environ.pop("FAKE_TS_STATE"); os.environ.pop("FAKE_TS_SERVE")
            st, j, _ = await post(s, "remote_ts_config", {"https": True})
            calls = open(log_f).read()
            rec("ts config: wlaczenie HTTPS wola `serve --bg --https=443` na nasz port", j.get("ok") and "serve --bg --https=443 http://127.0.0.1:8799" in calls, calls[-200:])
            st, j, _ = await post(s, "remote_ts_config", {"https": False})
            rec("ts config: wylaczenie HTTPS wola `serve --https=443 off`", j.get("ok") and "serve --https=443 off" in open(log_f).read())
            st, j, _ = await post(s, "remote_ts_config", {"allow": True})
            rec("ts config: wlaczenie dostepu zapisuje sie w remote.json", j.get("ok") and json.load(open(os.path.join(TMP, "remote.json")))["ts_allow"] is True)
            await post(s, "remote_ts_config", {"allow": False})
        finally:
            os.environ["PATH"] = old_path
        st, j, _ = await post(s, "remote_ts_status")
        rec("ts status bez programu tailscale: installed=false, bez bledu serwera", j.get("ok") and (j.get("data") or {}).get("installed") is False, j)

        # --- instalowanie i usuwanie cloudflared z poziomu programu (lokalny serwer udaje GitHub; plik trafia do katalogu testowego)
        import hashlib, platform
        R.local_exe = os.path.join(TMP, "bin", "cloudflared.exe" if os.name == "nt" else "cloudflared")
        R.exe = R.local_exe
        mach = platform.machine().lower()
        asset = "cloudflared-windows-amd64.exe" if os.name == "nt" else "cloudflared-linux-" + ({"x86_64": "amd64", "amd64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(mach) or "arm")
        payload = b"MZ-fake-binary" if os.name == "nt" else b"#!/bin/sh\necho cloudflared version test\n"
        digest = "sha256:" + hashlib.sha256(payload).hexdigest()
        api = {"tag_name": "v-test", "assets": [{"name": asset, "digest": digest, "browser_download_url": "http://127.0.0.1:8798/file"}]}

        async def h_api(request):
            return web.json_response(api)

        async def h_file(request):
            return web.Response(body=payload)
        fapp = web.Application(); fapp.router.add_get("/api", h_api); fapp.router.add_get("/file", h_file)
        frun = web.AppRunner(fapp); await frun.setup(); await web.TCPSite(frun, "127.0.0.1", 8798).start()
        remote.CF_API = "http://127.0.0.1:8798/api"
        old_pid = None
        try:
            # zdalnie zablokowane
            for op in ("remote_cf_install", "remote_cf_remove", "remote_ts_install", "remote_ts_remove"):
                st, j, _ = await post(s, op, {}, H("198.51.100.2", **cookie))
                rec(f"zdalnie zablokowane: {op}", st == 403, st)
            st, j, _ = await post(s, "remote_cf_install")
            rec("cloudflared: instalacja przy dzialajacym tunelu odmowa", not j.get("ok") and "tunel" in j.get("error", ""), j.get("error"))
            await R.stop()  # dalej tunel jest wylaczony (instalowac i usuwac mozna tylko przy wylaczonym)
            # zla suma kontrolna
            api["assets"][0]["digest"] = "sha256:" + "0" * 64
            st, j, _ = await post(s, "remote_cf_install")
            rec("cloudflared: zla suma kontrolna odrzucona", not j.get("ok") and "sum" in j.get("error", ""), j.get("error"))
            rec("po odrzuceniu nie zostaje plik", not os.path.exists(R.local_exe) and not any(f.startswith("cloudflared.part") for f in os.listdir(os.path.dirname(R.local_exe))))
            # brak sumy kontrolnej
            api["assets"][0]["digest"] = None
            st, j, _ = await post(s, "remote_cf_install")
            rec("cloudflared: brak sumy kontrolnej = odmowa", not j.get("ok") and "sum" in j.get("error", ""), j.get("error"))
            api["assets"][0]["digest"] = digest
            if os.name == "nt":  # nieprawidlowy podpis (atrapa niepodpisana)
                st, j, _ = await post(s, "remote_cf_install")
                rec("cloudflared (Windows): niepodpisany plik odrzucony", not j.get("ok") and "podpis" in j.get("error", ""), j.get("error"))
                remote.CF_REQUIRE_SIG = False
            st, j, _ = await post(s, "remote_cf_install")
            rec("cloudflared: poprawny plik zainstalowany", j.get("ok") and j["data"]["version"] == "v-test" and os.path.exists(R.local_exe), j)
            rec("cloudflared: znacznik zainstalowane-przez-MeshCore", os.path.exists(R.marker("cloudflared")))
            rec("status: cf_local i installed", j.get("ok") and j["data"]["status"]["cf_local"] and j["data"]["status"]["installed"] and j["data"]["status"]["cf_marker"], j)
            st, j, _ = await post(s, "remote_cf_install")
            rec("cloudflared: ponowna instalacja odmowa", not j.get("ok") and "już" in j.get("error", ""), j.get("error"))
            R.proc = await asyncio.create_subprocess_exec(sys.executable, "-c", "import time; time.sleep(600)")
            st, j, _ = await post(s, "remote_cf_remove")
            rec("cloudflared: nie usuwa przy dzialajacym tunelu", not j.get("ok") and "tunel" in j.get("error", "") and os.path.exists(R.local_exe), j.get("error"))
            await R.stop()
            R.cfg["token"] = "tajny-token"; R.save()
            st, j, _ = await post(s, "remote_cf_remove")
            rec("cloudflared: usuniety z folderu programu", j.get("ok") and not os.path.exists(R.local_exe), j)
            rec("cloudflared: token tunelu wyczyszczony", R.cfg["token"] == "" and "tajny-token" not in open(os.path.join(TMP, "remote.json"), encoding="utf-8").read())
            rec("cloudflared: znacznik usuniety", not os.path.exists(R.marker("cloudflared")))
            st, j, _ = await post(s, "remote_cf_remove")
            rec("cloudflared: usuwanie gdy go nie ma = czytelny blad", not j.get("ok") and "nie ma" in j.get("error", ""), j.get("error"))
        finally:
            remote.CF_REQUIRE_SIG = True
            await frun.cleanup()
            R.proc = None

        # --- Tailscale: instalowanie i odlaczanie (winget udawany brakiem; nie instalujemy nic naprawde)
        orig_which = remote.shutil.which
        remote.shutil.which = lambda n, *a, **k: None if n == "winget" else orig_which(n, *a, **k)
        fake_dir2 = os.path.join(TMP, "fakebin")
        old_path2 = os.environ["PATH"]
        try:
            st, j, _ = await post(s, "remote_ts_install")
            rec("ts install: bez winget czytelny blad (Windows) / instrukcja roota (Linux)", not j.get("ok") and ("winget" in j.get("error", "") or "root" in j.get("error", "")), j.get("error"))
            os.environ["PATH"] = fake_dir2 + os.pathsep + old_path2  # dalej: udawany program tailscale
            st, j, _ = await post(s, "remote_ts_install")
            rec("ts install: gdy Tailscale juz jest, odmowa (Windows)", os.name != "nt" or (not j.get("ok") and "już" in j.get("error", "")), j.get("error"))
            R.cfg["ts_allow"] = True; R.save()
            open(R.marker("tailscale"), "w").write("1")
            open(log_f, "w").close()
            st, j, _ = await post(s, "remote_ts_remove", {})
            rec("ts remove: odlacza (dostep wylaczony, serve zdjete)", j.get("ok") and R.cfg["ts_allow"] is False and "serve --https=443 off" in open(log_f).read(), j)
            rec("ts remove bez uninstall: program i znacznik zostaja", os.path.exists(R.marker("tailscale")))
            st, j, _ = await post(s, "remote_ts_remove", {"uninstall": True})
            rec("ts remove z uninstall bez winget: nie kasuje, podaje co zrobic", j.get("ok") and ("Aplikacje" in j["data"]["message"] or "apt remove" in j["data"]["message"]), j)
            os.remove(R.marker("tailscale"))
            st, j, _ = await post(s, "remote_ts_remove", {"uninstall": True})
            rec("ts remove z uninstall: nie odinstaluje, gdy nie my go zainstalowalismy", not j.get("ok") and "nie został zainstalowany" in j.get("error", ""), j.get("error"))
            st, j, _ = await post(s, "remote_ts_status")
            rec("ts status zawiera marker i platforme", j.get("ok") and j["data"]["marker"] is False and j["data"]["platform"] in ("windows", "linux"), j)
        finally:
            remote.shutil.which = orig_which
            os.environ["PATH"] = old_path2

        # --- wylaczenie tunelu konczy sesje
        await R.stop()
        st, j, _ = await post(s, "state", headers=H("198.51.100.2", **cookie))
        rec("po wylaczeniu tunelu zadania zdalne odrzucone", st == 403, st)
        R.proc = await asyncio.create_subprocess_exec(sys.executable, "-c", "import time; time.sleep(600)")
        st, j, _ = await post(s, "state", headers=H("198.51.100.2", **cookie))
        rec("po ponownym wlaczeniu stara sesja jest uniewazniona", st == 401, st)
        await R.stop()

    await runner.cleanup()
    w = max(len(n) for n, *_ in results)
    for n, good, d in results:
        print(f"{'PASS' if good else 'FAIL'}  {n:<{w}}  {'' if good else d}")
    f = sum(1 for r in results if not r[1])
    print(f"\n{len(results) - f}/{len(results)} OK" + (f", {f} BLEDOW" if f else ""))
    return f


if __name__ == "__main__":
    sys.exit(1 if asyncio.run(main()) else 0)
