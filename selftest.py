"""Testy wewnetrzne MeshCore PC.

Uruchom przy dzialajacym serwerze:  venv\\Scripts\\python.exe selftest.py
Nie wysyla anonsow ani wiadomosci. Dotyka radia tylko lekkimi zapytaniami o status/ping (--radio).
"""
import asyncio, json, os, re, sys, time, urllib.error, urllib.request

BASE = "http://127.0.0.1:8765"
RADIO = "--radio" in sys.argv
results = []


def call(op, body=None, timeout=120):
    req = urllib.request.Request(f"{BASE}/api/{op}", data=json.dumps(body or {}).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:  # serwer zwraca JSON takze przy 404/401/403
        return json.loads(e.read())


def check(name, fn):
    t0 = time.time()
    try:
        detail = fn()
        results.append((name, True, str(detail or "")[:150], time.time() - t0))
    except Exception as e:
        results.append((name, False, f"{type(e).__name__}: {e}"[:200], time.time() - t0))


def ok(op, body=None, timeout=120):
    r = call(op, body, timeout)
    assert r["ok"], r.get("error")
    return r["data"]


def fails(op, body=None):
    r = call(op, body)
    assert not r["ok"], "powinno byc odrzucone"
    return r["error"]


# ------------------------------------------------------------------ strona i serwer
def t_index():
    html = urllib.request.urlopen(BASE + "/").read().decode()
    assert "MeshCore PC" in html and "<script>" in html
    return f"{len(html)} znakow"


def t_unknown_op():
    r = call("nie_ma_takiej")
    assert not r["ok"]
    return r["error"]


def t_bind_local():
    import socket
    ip = socket.gethostbyname(socket.gethostname())
    s = socket.socket(); s.settimeout(2)
    try:
        s.connect((ip, 8765))
    except Exception:
        return f"nasluch tylko na 127.0.0.1 (nie odpowiada na {ip})"
    finally:
        s.close()
    raise AssertionError(f"serwer dostepny w sieci pod {ip}:8765")


def t_ws():
    import aiohttp

    async def go():
        async with aiohttp.ClientSession() as s:
            async with s.ws_connect("ws://127.0.0.1:8765/ws", timeout=5) as ws:
                await ws.close()
        return "polaczenie WebSocket ok"
    return asyncio.run(go())


# ------------------------------------------------------------------ urzadzenia
def t_state():
    d = ok("state")
    devs = d["devices"]
    assert devs, "brak urzadzen"
    bad = [x["id"] for x in devs if x["enabled"] and x["status"] != "connected"]
    assert not bad, f"niepolaczone: {bad}"
    return ", ".join(f"{x['id']}={x['status']}" for x in devs)


def per_device(name, fn):
    for d in ok("state")["devices"]:
        if d["enabled"] and d["status"] == "connected":
            check(f"{name} [{d['id']}]", lambda d=d: fn(d["id"]))


def t_contacts(dev):
    c = ok("contacts", {"device": dev})
    assert len(c) > 0
    assert all("key" in x and "name" in x for x in c)
    return f"{len(c)} kontaktow, {sum(1 for x in c if x['fav'])} ulubionych"


def t_settings(dev):
    s = ok("settings_get", {"device": dev})
    assert s["self"].get("name")
    assert s["self"].get("radio_freq")
    chans = [c for c in s["channels"] if c["name"]]
    assert chans
    return f"{s['self']['name']} {s['self']['radio_freq']} MHz, kanalow {len(chans)}, fw {s['device_info'].get('ver')}"


def t_rpt_list(dev):
    r = ok("rpt_list", {"device": dev})
    assert isinstance(r, list)
    return f"{len(r)} repeaterow"


def t_pending(dev):
    return f"{len(ok('pending_list', {'device': dev}))} oczekujacych"


def t_uri(dev):
    r = ok("contact_uri", {"device": dev})
    assert r["uri"].startswith("meshcore://") and "viewBox" in r["svg"]
    return f"link {len(r['uri'])} znakow, QR ok"


def t_contact_raw(dev):
    c = ok("contacts", {"device": dev})[0]
    r = ok("contact_raw", {"device": dev, "key": c["key"]})
    assert r.get("public_key") == c["key"]
    return c["name"]


def t_settings_time(dev):
    r = ok("settings_set", {"device": dev, "settings": {"sync_time": True}})
    assert "time" in r["applied"], r
    return "zegar zsynchronizowany"


def t_backup(dev):
    r = ok("backup_create", {"device": dev, "include_key": False})
    fn = r["file"]
    lst = ok("backup_list")
    assert any(b["file"] == fn for b in lst)
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "backups", fn)
    j = json.load(open(path, encoding="utf-8"))
    assert j["private_key"] is None and j["contacts"] and j["config"]["channels"]
    assert not re.search(r'"private_key": "[0-9a-f]{64,}', open(path, encoding="utf-8").read())
    ok("backup_delete", {"file": fn})
    assert not any(b["file"] == fn for b in ok("backup_list"))
    return f"{r['contacts']} kontaktow, {r['channels']} kanalow, bez klucza, usunieto"


def t_restore_bad(dev):
    r = call("backup_restore", {"device": dev, "file": "../../server.py", "what": {"settings": True}})
    assert not r["ok"]
    return r["error"]


# ------------------------------------------------------------------ dane i funkcje
def t_messages():
    for kind in ({"kind": "chan", "chan": 1}, {"kind": "dm", "peer": ""}, {}):
        ok("messages", dict(kind, limit=5))
    return f"peers DM: {len(ok('dm_peers'))}"


def t_samples():
    r = ok("samples", {"hours": 24})
    assert r["rows"] and r["names"]
    devs = sorted({x['device'] for x in r['rows']})
    return f"{len(r['rows'])} probek, zrodla: {devs}"


def t_rxlog():
    rows = ok("rxlog", {"limit": 50})
    assert rows
    h8 = sum(1 for r in rows if "hash8" in (r["info"] or ""))
    st = ok("rxlog_stats", {"hours": 24})
    return f"{len(rows)} wpisow, z hash8: {h8}, statystyki: {[(s['device'], s['n']) for s in st]}"


def t_tests_list():
    return f"{len(ok('tests'))} zapisanych testow"


def t_qr():
    r = ok("qr", {"text": "meshcore://" + "ab" * 70})
    assert r["svg"].startswith("<svg viewBox")
    return "svg ok"


def t_parse():
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import importlib.util
    spec = importlib.util.spec_from_file_location("srv_parse", os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.py"))
    # nie importujemy calego serwera (uruchomilby baze); testujemy funkcje przez wydobycie zrodla
    src = open(spec.origin, encoding="utf-8").read()
    start = src.index("def parse_contact_text")
    end = src.index("async def op_contact_import")
    ns = {"re": re, "tr": lambda s, **k: s.format(**k) if k else s}
    exec("from urllib.parse import urlparse, parse_qs, unquote\n" + src[start:end], ns)
    p = ns["parse_contact_text"]
    key = "ab" * 32
    card, ct = p(f"meshcore://contact/add?name=Test+Node+%E2%9A%A1%EF%B8%8F1&public_key={key}&type=1")
    assert card is None and ct["public_key"] == key and ct["adv_name"] == "Test Node \u26a1\ufe0f1" and ct["type"] == 1
    card, ct = p("meshcore://1100abcdef")
    assert card == bytes.fromhex("1100abcdef") and ct is None
    card, ct = p("  1100abcdef  ")
    assert card is not None
    for bad in ("", "cos", "meshcore://contact/add?name=x", "meshcore://zzzz"):
        try:
            p(bad)
        except ValueError:
            continue
        raise AssertionError(f"przyjeto zly tekst: {bad!r}")
    return "linki add?..., meshcore://hex, hex, odrzucanie zlych"


def t_import_bad(dev):
    e = fails("contact_import", {"device": dev, "text": "to nie jest kontakt"})
    return e


def t_hash8():
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.py"), encoding="utf-8").read()
    start, end = src.index("def packet_hash8"), src.index("def split_sender")
    ns = {"hashlib": __import__("hashlib")}
    exec(src[start:end], ns)
    h = ns["packet_hash8"]({"pkt_payload": b"abc", "payload_type": 5})
    import hashlib
    assert h == hashlib.sha256(b"\x05abc").digest()[:8].hex().upper() and len(h) == 16
    assert ns["packet_hash8"]({"pkt_payload": None, "payload_type": 5}) is None
    return h


def t_nodes(dev):
    r = ok("nodes", {"device": dev})
    n = r["nodes"]
    assert n and r["in_radio"] <= r["max"] + 1, (len(n), r["in_radio"], r["max"])
    assert sum(1 for x in n if x["in_radio"]) == r["in_radio"]
    assert all(len(x["key"]) == 64 for x in n)
    return f"{len(n)} wezlow w bazie, {r['in_radio']}/{r['max']} w radiu, tylko u nas {sum(1 for x in n if not x['in_radio'])}"


def t_sync(dev):
    r = ok("contacts_sync", {"device": dev}, timeout=200)
    assert r["complete"] and r["in_radio"] <= r["max"], r
    return f"w radiu {r['in_radio']}/{r['max']}, usunieto z pamieci {r['pruned']}, baza {r['known']}"


def t_readd_guards(dev):
    e = fails("contact_readd", {"device": dev, "key": "ab" * 32})
    n = ok("nodes", {"device": dev})["nodes"]
    inr = next(x for x in n if x["in_radio"])
    e2 = fails("node_forget", {"device": dev, "key": inr["key"]})
    return f"nieznany klucz: {e} | wezel z radia nie do usuniecia z bazy: {e2}"


def t_verify_advert():
    import struct
    from Crypto.PublicKey import ECC
    from Crypto.Signature import eddsa
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.py"), encoding="utf-8").read()
    ns = {}
    exec(src[src.index("def verify_advert"):src.index("def valid_pos")], ns)
    v = ns["verify_advert"]
    key = ECC.generate(curve="Ed25519")
    pub = key.public_key().export_key(format="raw")
    app = bytes([0x92]) + struct.pack("<ii", 47050000, 8310000) + b"Test Node"
    ts = struct.pack("<I", 1796600000)
    sig = eddsa.new(key, "rfc8032").sign(pub + ts + app)
    assert v(pub + ts + sig + app)
    assert not v(pub + ts + sig + app.replace(b"Test", b"Evil")), "zmieniona nazwa nie moze przejsc"
    assert not v(pub + struct.pack("<I", 1796600001) + sig + app), "zmieniony czas nie moze przejsc"
    assert not v(ECC.generate(curve="Ed25519").public_key().export_key(format="raw") + ts + sig + app), "obcy klucz nie moze przejsc"
    assert not v(b"") and not v(None) and not v((pub + ts + sig + app)[:60])
    return "podpis anonsu: prawidlowy tak, podrobiony nie"


def t_profile():
    """Po polaczeniu program sam czyta z radia pelna konfiguracje (profil)."""
    end = time.time() + 60
    while time.time() < end:
        devs = [x for x in ok("state")["devices"] if x["status"] == "connected"]
        if devs and all(x.get("profile") for x in devs):
            break
        time.sleep(3)
    bad = [x["id"] for x in devs if not x.get("profile")]
    assert not bad, f"brak profilu: {bad}"
    p = devs[0]["profile"]
    assert p["firmware"] and p["radio"][0] and p["channels"] and p["contacts"] > 0, p
    return ", ".join(f"{x['id']}: fw {x['profile']['firmware']}, kanaly {len(x['profile']['channels'])}, kontakty {x['profile']['contacts']}/{x['profile']['max_contacts']}" for x in devs)


def t_bot_reply():
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.py"), encoding="utf-8").read()
    ns = {"re": re}
    exec(src[src.index("ROUTE_RE = "):src.index("def find_reply")], ns)
    p = ns["parse_bot_reply"]("@[\U0001F4A3DemoNode] 477b,2d8c,cafe (3 hops) | 5.6s | 32.0km")
    assert p == {"route": "477b,2d8c,cafe", "bot_hops": 3, "bot_time_s": 5.6, "bot_km": 32.0}, p
    q = ns["parse_bot_reply"]("@[X] brak trasy")
    assert q["route"] is None and q["bot_hops"] is None
    return "trasa, hopy, czas i dystans z odpowiedzi bota"


def t_find_reply():
    """Odpowiedz dla nas: wiadomosc z @[nasza nazwa] od kogos innego, takze gdy doszla tylko do drugiego radia."""
    src = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "server.py"), encoding="utf-8").read()
    class Dev:
        def __init__(self, rc): self.id, self.recent_chan = rc[0], rc[1]
    me = "💣DemoNode"
    devs = {"a": Dev(("a", [(100.0, 1, "Inny: @[Ktos] 11,22 (2 hops) | 3.0s | 5.0km"), (101.0, 1, me + ": T")])),
            "b": Dev(("b", [(102.0, 1, "Bot-X: @[" + me + "] 477b,2d8c,cafe (3 hops) | 5.6s | 32.0km"), (103.0, 0, "Bot-X: @[" + me + "] inny kanal")]))}
    ns = {"re": re, "devices": devs}
    exec(src[src.index("def split_sender"):src.index("async def store_message")], ns)
    exec(src[src.index("def find_reply"):src.index("async def run_test")], ns)
    r = ns["find_reply"](me, 1, 99.0)
    assert r and r[1] == "b" and r[2] == "Bot-X" and "477b" in r[3], r      # znaleziona w odbiorze drugiego radia, od bota
    assert ns["find_reply"](me, 1, 105.0) is None                          # starsze niz wyslanie testu: nie liczy sie
    assert ns["find_reply"]("Nieobecny", 1, 99.0) is None                  # odpowiedz dla kogos innego: nie nasza
    assert ns["find_reply"](me, 0, 99.0)[3].endswith("inny kanal") and ns["find_reply"](me, 2, 99.0) is None   # tylko wlasciwy kanal
    return "odpowiedz tylko dla nas, z obu radi, tylko po wyslaniu"


def t_channels_known(dev):
    chans = ok("channels_known", {"device": dev})
    s = ok("settings_get", {"device": dev})
    on = [c for c in chans if c["on_radio"]]
    names = {c["name"] for c in s["channels"] if c["name"]}
    assert {c["name"] for c in on} == names, (sorted(names), [c["name"] for c in on])
    e1 = fails("channel_restore", {"device": dev, "secret": "ab" * 16})
    e2 = fails("channel_restore", {"device": dev, "secret": on[0]["secret"]})
    return f"znane programowi: {len(chans)}, w radiu: {len(on)} | nieznany: {e1} | juz w radiu: {e2}"


def t_scan():
    r = ok("devices_scan", {"timeout": 5}, timeout=30)
    return f"{len(r)} urzadzen MeshCore w zasiegu (polaczone z PC nie sa widoczne)"


# ------------------------------------------------------------------ radio (tylko z --radio)
def t_rpt_status(dev):
    r = ok("rpt_status", {"device": dev}, timeout=100)
    tot = r["nb_recv"] + r["recv_errors"]
    return f"szum {r['noise_floor']} dBm, uptime {r['uptime']/3600:.0f} h, bledy CRC {100*r['recv_errors']/tot:.0f}%"


def t_ping(dev):
    c = [x for x in ok("rpt_list", {"device": dev})][0]
    r = ok("ping", {"device": dev, "key": c["key"], "count": 2}, timeout=100)
    assert r["received"] >= 1, r
    return f"{r['name']}: {r['received']}/{r['sent']}, {r['avg']} ms"


def t_neigh(dev):
    r = ok("rpt_neighbours", {"device": dev}, timeout=100)
    return f"sasiadow: {len(r.get('neighbours', []))}"


def main():
    check("strona glowna", t_index)
    check("nieznana operacja", t_unknown_op)
    check("serwer tylko lokalnie", t_bind_local)
    check("WebSocket", t_ws)
    check("stan i polaczenia", t_state)
    per_device("kontakty", t_contacts)
    per_device("ustawienia i kanaly", t_settings)
    per_device("lista repeaterow", t_rpt_list)
    per_device("oczekujace kontakty", t_pending)
    per_device("link i QR wlasnego wezla", t_uri)
    per_device("szczegoly kontaktu", t_contact_raw)
    per_device("synchronizacja zegara", t_settings_time)
    per_device("kopia zapasowa (utworz/odczytaj/usun)", t_backup)
    per_device("przywracanie: zla sciezka odrzucona", t_restore_bad)
    per_device("import: zly tekst odrzucony", t_import_bad)
    per_device("baza wezlow", t_nodes)
    per_device("kanaly znane programowi", t_channels_known)
    per_device("synchronizacja z tabela radia", t_sync)
    per_device("ochrona: przywracanie i usuwanie z bazy", t_readd_guards)
    check("weryfikacja podpisu anonsu", t_verify_advert)
    check("odpowiedz bota: trasa, hopy, czas, dystans", t_bot_reply)
    check("odpowiedz bota: wyszukiwanie odpowiedzi dla nas", t_find_reply)
    check("profil radia odczytany przy polaczeniu", t_profile)
    check("wiadomosci i rozmowy", t_messages)
    check("probki i wykresy", t_samples)
    check("dziennik odbioru + hash pakietu", t_rxlog)
    check("historia testow", t_tests_list)
    check("generator QR", t_qr)
    check("parser linkow kontaktow", t_parse)
    check("algorytm hashu pakietu", t_hash8)
    check("skan BLE", t_scan)
    if RADIO:
        devs = [d for d in ok("state")["devices"] if d["status"] == "connected"]
        if devs:
            d = devs[0]["id"]
            check(f"status repeatera (radio) [{d}]", lambda: t_rpt_status(d))
            check(f"ping repeatera (radio) [{d}]", lambda: t_ping(d))
            check(f"sasiedzi repeatera (radio) [{d}]", lambda: t_neigh(d))

    w = max(len(n) for n, *_ in results)
    for n, good, d, dt in results:
        print(f"{'PASS' if good else 'FAIL'}  {n:<{w}}  {dt:5.1f}s  {d}")
    f = sum(1 for r in results if not r[1])
    print(f"\n{len(results) - f}/{len(results)} OK" + (f", {f} BLEDOW" if f else ""))
    sys.exit(1 if f else 0)


if __name__ == "__main__":
    main()
