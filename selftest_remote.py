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
        for op in ("settings_set", "channel_set", "channel_add", "contacts_config_set", "node_lookup", "positions_fill", "lookup_setting", "rpt_cmd", "contact_remove", "contacts_copy", "contact_readd", "node_forget"):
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
