"""Serwer demonstracyjny: ten sam interfejs (web/), ale ze zmyslonymi danymi i bez radia i Bluetooth.

Sluzy do zrzutow ekranu w README i do pracy nad interfejsem bez urzadzen. Wszystkie nazwy, znaki wywolawcze,
klucze i pozycje sa wymyslone. Nic nie jest wysylane ani zapisywane.

    python tools/demo_server.py            # http://127.0.0.1:8790
"""
import asyncio, hashlib, json, os, random, sys, time
from aiohttp import web

HERE = os.path.dirname(os.path.abspath(__file__))
WEB = os.path.join(os.path.dirname(HERE), "web")
PORT = int(os.environ.get("DEMO_PORT", "8790"))
R = random.Random(7)
NOW = time.time()
HOME = (47.0500, 8.3100)  # wymyslony punkt odniesienia


def key(name):
    return hashlib.sha256(name.encode()).hexdigest()


def hashes(name, n=2):
    return key(name)[:n * 2]


# ---------------------------------------------------------------- kontakty
RPT = [("Demo-Hill-RPT", 0.4, 0.3), ("North-Ridge-RPT", 6.1, 1.2), ("Lakeside-RPT", 4.4, -3.0), ("Old-Tower-RPT", 9.3, -0.5),
       ("Valley-East-RPT", 12.8, 5.5), ("Central-Station-RPT", 8.0, -6.0), ("Forest-Hut-RPT", 15.2, 2.2),
       ("Airfield-RPT", 18.7, -2.4), ("Church-Hill-RPT", 5.2, 4.1), ("West-Pass-RPT", 21.0, -8.8)]
CHAT = ["Alice", "Bob ☕", "Charlie", "Dana T-Deck", "Eve", "Frank", "Grace 🌿", "Heidi", "Ivan", "Judy"]
CONTACTS = []
for i, (n, dx, dy) in enumerate(RPT):
    CONTACTS.append({"key": key(n), "name": n, "type": 2, "fav": i < 3, "last_advert": NOW - R.randint(60, 90000),
                     "lat": HOME[0] + dy / 111, "lon": HOME[1] + dx / 75, "path": 0 if i < 3 else R.choice([1, 2, -1]),
                     "dist": (dx * dx + dy * dy) ** 0.5, "az": (R.random() * 360)})
for i, n in enumerate(CHAT):
    dx, dy = R.uniform(-20, 20), R.uniform(-20, 20)
    CONTACTS.append({"key": key(n), "name": n, "type": 1, "fav": i < 3, "last_advert": NOW - R.randint(300, 400000),
                     "lat": HOME[0] + dy / 111, "lon": HOME[1] + dx / 75, "path": R.choice([-1, -1, 1, 2, 3]),
                     "dist": (dx * dx + dy * dy) ** 0.5, "az": R.random() * 360})
CONTACTS.append({"key": key("Demo Room"), "name": "Demo Room", "type": 3, "fav": False, "last_advert": NOW - 7200,
                 "lat": HOME[0] - 0.045, "lon": HOME[1] + 0.06, "path": -1, "dist": 6.2, "az": 140})
BYNAME = {c["name"]: c for c in CONTACTS}
# wezly, ktore program zna z anonsow, a ktorych nie ma (juz) w tabeli radia
ONLY_HERE = [("Far-Peak-RPT", 2, 24.0, 9.0), ("Old-Mill-RPT", 2, -11.0, 7.5), ("Quarry-RPT", 2, 16.5, -12.0), ("Emma", 1, -6.0, 3.0),
             ("Frodo T-Deck", 1, 9.5, 11.0), ("Garden-Sensor", 4, 3.0, -2.5)]
NODES = [dict(c, in_radio=True, heard=R.randint(3, 80), last_seen=c["last_advert"]) for c in CONTACTS]
for n, typ, dx, dy in ONLY_HERE:
    NODES.append({"key": key(n), "name": n, "type": typ, "fav": False, "last_advert": NOW - R.randint(86400, 6 * 86400), "last_seen": NOW - R.randint(86400, 6 * 86400),
                  "lat": HOME[0] + dy / 111, "lon": HOME[1] + dx / 75, "path": None, "dist": (dx * dx + dy * dy) ** 0.5, "az": R.random() * 360, "in_radio": False, "heard": R.randint(1, 9)})
PENDING = [{"key": key("Newcomer"), "name": "Newcomer", "type": 1, "dist": 7.2},
           {"key": key("Hilltop-RPT"), "name": "Hilltop-RPT", "type": 2, "dist": 24.6}]
RPT_KEY = BYNAME["Demo-Hill-RPT"]["key"]

DEVICES = [
    {"id": "a", "name": "Heltec V4", "address": "AA:BB:CC:00:11:22", "enabled": True, "status": "connected", "err": "",
     "node_name": "DemoNode", "pubkey": key("demo")[:16], "pubkey_full": key("demo"), "radio": [869.618, 62.5, 8, 8], "tx": 20,
     "lat": HOME[0], "lon": HOME[1], "channels": ["Public", "#bot", "#test"],
     "stats": {"noise_floor": -113, "recv": 4210, "recv_errors": 1180},
     "profile": {"read_at": int(NOW) - 300, "firmware": "v1.18.0", "radio": [869.618, 62.5, 8, 8], "tx": 20, "channels": ["Public", "#bot", "#test"], "contacts": 21, "max_contacts": 350}},
    {"id": "b", "name": "LilyGo T3-S3", "address": "AA:BB:CC:00:11:33", "enabled": True, "status": "connected", "err": "",
     "node_name": "DemoNode", "pubkey": key("demo")[:16], "pubkey_full": key("demo"), "radio": [869.618, 62.5, 8, 8], "tx": 20,
     "lat": HOME[0], "lon": HOME[1], "channels": ["Public", "#bot", "#test"],
     "stats": {"noise_floor": -115, "recv": 3890, "recv_errors": 410},
     "profile": {"read_at": int(NOW) - 300, "firmware": "v1.18.0", "radio": [869.618, 62.5, 8, 8], "tx": 20, "channels": ["Public", "#bot", "#test"], "contacts": 21, "max_contacts": 350}},
]


def msg(i, ago, kind, chan, peer, sender, text, hops, snr, direction, status=None, info=None, devices="a,b", via=None):
    return {"id": i, "ts": NOW - ago, "kind": kind, "chan": chan, "peer": peer, "sender": sender, "text": text, "hops": hops,
            "snr": snr, "direction": direction, "devices": devices, "status": status, "info": info, "via": via,
            "peer_name": next((c["name"] for c in CONTACTS if c["key"].startswith(peer or "~")), peer) if kind == "dm" else None}


def dm_route(names, h8):
    """Trasa i hash przychodzacej wiadomosci prywatnej (tak jak ja dopasowuje serwer z dziennika odbioru)."""
    return {"hash8": h8, "route": [{"hash": hashes(n), "name": n} for n in names]}


def echo(names, further, echoes, snr):
    nm = lambda n: {"hash": hashes(n), "name": n}
    return {"hash8": "7CE756A1A5560217", "echoes": echoes, "first_hop": [nm(n) for n in names], "further": [nm(n) for n in further],
            "best_snr": snr, "min_hops": 0}


MESSAGES = [
    msg(1, 5400, "chan", 0, "", "Alice", "Good morning everyone, anyone on the ridge today?", 2, 9.5, "in"),
    msg(2, 5300, "chan", 0, "", "Bob ☕", "@[DemoNode] yes, heading up around ten", 3, 7.0, "in"),
    msg(3, 5100, "chan", 0, "", "Dana T-Deck", "Signal from the north is great this morning", 1, 11.25, "in"),
    msg(4, 4800, "chan", 0, "DemoNode", "DemoNode", "Thanks! Testing the new antenna height", 0, None, "out", "heard",
        echo(["Demo-Hill-RPT", "Church-Hill-RPT"], ["North-Ridge-RPT", "Lakeside-RPT", "Old-Tower-RPT"], 9, 12.5), "a", "a"),
    msg(5, 3000, "chan", 0, "", "Charlie", "Copy, 4 hops from here", 4, 5.25, "in"),
    msg(6, 1800, "chan", 1, "DemoNode", "DemoNode", "T", 0, None, "out", "heard",
        echo(["Demo-Hill-RPT"], ["North-Ridge-RPT", "Old-Tower-RPT"], 6, 13.0), "a", "b"),
    msg(7, 1770, "chan", 1, "", "Demo-Bot", "@[DemoNode] Test received: hops 3, route Demo-Hill > North-Ridge > Old-Tower", 3, 10.5, "in"),
    msg(8, 900, "chan", 1, "DemoNode", "DemoNode", "P", 0, None, "out", "noecho", None, "a", "a"),
    msg(9, 200, "chan", 0, "", "Eve", "Anyone tried the new firmware yet?", 2, 8.25, "in"),
    msg(20, 7000, "dm", None, key("Alice")[:12], "Alice", "Are we still on for Saturday?", 1, 10.0, "in"),
    msg(21, 6900, "dm", None, key("Alice")[:12], "DemoNode", "Yes, meeting at the hut at noon", 0, None, "out", "ack",
        {"attempt": 1, "max": 5, "rtt_ms": 4200, **dm_route(["Church-Hill-RPT", "Demo-Hill-RPT"], "5B21C7E0A94D3F68"), "ack": True,
         "msg": {"hash8": "99E43FA87E7619F2", "kind": "direct", "route": [{"hash": hashes(n), "name": n} for n in ("Demo-Hill-RPT", "Church-Hill-RPT")]}}, "a", "a"),
    msg(22, 6000, "dm", None, key("Alice")[:12], "Alice", "Perfect, I will bring the spare antenna", 1, 9.0, "in", None,
        dm_route(["Demo-Hill-RPT"], "3F9A41C07B52D8E6")),
    msg(23, 2400, "dm", None, key("Alice")[:12], "DemoNode", "Battery is at 70 percent, should be fine", 0, None, "out", "ack",
        {"attempt": 2, "max": 5, "rtt_ms": 23800, "hash8": "C94E10B7283AFD05", "ack": True}, "a", "a"),
    msg(24, 600, "dm", None, key("Alice")[:12], "DemoNode", "Are you there? Radio check", 0, None, "out", "noack",
        {"attempt": 5, "max": 5, "msg": {"hash8": "E17D4A09B6C2F853", "kind": "flood", "route": [{"hash": hashes(n), "name": n} for n in ("Demo-Hill-RPT", "North-Ridge-RPT")]}}, "a", "a"),
    msg(30, 3600, "dm", None, key("Bob ☕")[:12], "Bob ☕", "Hello from the valley", 2, 6.5, "in", None,
        dm_route(["Valley-East-RPT", "Demo-Hill-RPT"], "A07C55D2193EB486")),
]
PEERS = [{"peer": key("Alice")[:12], "ts": NOW - 600, "n": 5, "name": "Alice"},
         {"peer": key("Bob ☕")[:12], "ts": NOW - 3600, "n": 1, "name": "Bob ☕"}]

# ---------------------------------------------------------------- probki (wykresy)
SAMPLES = []
for did, base_noise, err in (("a", -112, 0.28), ("b", -115, 0.1), ("rpt:" + RPT_KEY[:8], -117, 0.55)):
    recv = errors = 1000
    step = 600 if did.startswith("rpt") else 300
    for k in range(int(7 * 86400 / step)):
        ts = NOW - 7 * 86400 + k * step
        if R.random() < 0.06 and k > 0:  # przerwa w zbieraniu
            continue
        wave = 2.5 * __import__("math").sin(k / 90) + R.uniform(-1.2, 1.2) + (4 if (k // 288) % 3 == 1 and 100 < k % 288 < 190 else 0)
        n = max(1, int(8 + 4 * __import__("math").sin(k / 40 + len(did)) + R.randint(-2, 2)))
        recv += n
        errors += int(n * err / (1 - err) * R.uniform(0.3, 1.8))
        SAMPLES.append({"ts": ts, "device": did, "noise": round(base_noise + wave), "rssi": -R.randint(55, 95),
                        "snr": round(R.uniform(2, 13), 2), "recv": recv, "errors": errors, "sent": recv // 4, "bat": 4100 - k // 80})
NAMES = {"a": "Heltec V4", "b": "LilyGo T3-S3", "rpt:" + RPT_KEY[:8]: "Demo-Hill-RPT"}

RXLOG = []
for k in range(300):
    h8 = hashlib.sha256(str(k).encode()).hexdigest()[:16].upper()
    RXLOG.append({"ts": NOW - k * 41, "device": R.choice(["a", "b"]), "snr": round(R.uniform(-8, 13), 2), "rssi": -R.randint(60, 105),
                  "info": json.dumps({"hash8": h8, "payload_typename": R.choice(["GRP_TXT", "ADVERT", "TXT_MSG", "ACK", "PATH"]),
                                      "path": hashes(R.choice(RPT)[0]) + hashes(R.choice(RPT)[0]), "payload_length": R.randint(30, 150)})})

TESTS = [{"id": 1, "ts": NOW - 1800, "device": "a", "text": "T",
          "result": {"bot_reply": "@[DemoNode] Test received: 3 hops", "route": "11,6c,a0", "route_names": ["11=Demo-Hill-RPT", "6c=North-Ridge-RPT", "a0=Old-Tower-RPT"], "listened": 14}},
         {"id": 2, "ts": NOW - 90000, "device": "b", "text": "P", "result": {"bot_reply": None, "route": None, "route_names": [], "listened": 9}}]

NEIGH = [("North-Ridge-RPT", 2.5, 420), ("Church-Hill-RPT", 0.75, 1300), ("Lakeside-RPT", -1.5, 2500), ("Old-Tower-RPT", -4.25, 5200),
         ("Central-Station-RPT", -6.0, 9100), ("Valley-East-RPT", -8.75, 15200), ("Forest-Hut-RPT", -11.5, 41000)]
CONFIG = {"name": "Demo-Hill-RPT", "radio": "869.618,62.5,8,8", "tx": "20", "lat": "47.0500", "lon": "8.3100", "repeat": "on", "af": "1.0",
          "txdelay": "0.5", "direct.txdelay": "0.2", "rxdelay": "0.0", "int.thresh": "0", "multi.acks": "0", "flood.max": "64",
          "advert.interval": "240", "flood.advert.interval": "12", "path.hash.mode": "1", "loop.detect": "minimal"}


def qr(text):
    import segno, re
    s = segno.make(text, error="m").svg_inline(scale=1, border=3, dark="#000000", light="#ffffff")
    m = re.match(r'<svg width="(\d+)" height="(\d+)"', s)
    return s.replace(m.group(0), f'<svg viewBox="0 0 {m.group(1)} {m.group(2)}"', 1) if m else s


def dev(body):
    return next((d for d in DEVICES if d["id"] == body.get("device")), DEVICES[0])


def settings(body):
    d = dev(body)
    chans = [{"idx": 0, "name": "Public", "secret": "8b3387…", "hashtag_ok": False}, {"idx": 1, "name": "#bot", "secret": "4f1c0a…", "hashtag_ok": True},
             {"idx": 2, "name": "#test", "secret": "a9d2e3…", "hashtag_ok": True}] + [{"idx": i, "name": "", "secret": "", "hashtag_ok": False} for i in range(3, 8)]
    return {"pubkey": d["pubkey"], "self": {"name": "DemoNode", "radio_freq": 869.618, "radio_bw": 62.5, "radio_sf": 8, "radio_cr": 8,
            "tx_power": 20, "adv_lat": HOME[0], "adv_lon": HOME[1], "manual_add_contacts": False, "multi_acks": 0, "adv_loc_policy": 1},
            "device_info": {"model": d["name"], "ver": "v1.18.0", "fw_build": "15-Oct-2026"}, "autoadd": {"config": 2},
            "scope": {"scope_name": ""}, "path_hash_mode": 1, "custom_vars": {"gps": "0", "gps_interval": "60"}, "channels": chans}


async def ping(body):
    c = next((c for c in CONTACTS if c["key"] == body["key"]), CONTACTS[0])
    t = [1620, 1710, 1580][:int(body.get("count", 3))]
    return {"name": c["name"], "method": "status", "sent": len(t), "received": len(t), "min": min(t), "avg": sum(t) // len(t), "max": max(t),
            "tries": [{"ok": True, "rtt_ms": x} for x in t]}


async def trace(body):
    snrs = [12.0, -5.25, 0.25, 11.75]
    hs = [hashes(next(c["name"] for c in CONTACTS if c["key"] == k), int(body.get("hash_bytes", 2))) for k in body["hops"]]
    names = {hashes(c["name"], int(body.get("hash_bytes", 2))): [c["name"]] for c in CONTACTS}
    path = [{"hash": h, "snr": snrs[i % 4], "names": names.get(h, [])} for i, h in enumerate(hs)] + [{"hash": None, "snr": 11.75, "names": []}]
    return {"path": path, "sent_hashes": hs, "raw": {}}


async def neighbours(body):
    return {"neighbours_count": len(NEIGH), "neighbours": [{"pubkey": key(n)[:8], "secs_ago": s, "snr": snr, "names": [n]} for n, snr, s in NEIGH]}


async def status(body):
    return {"pubkey_pre": RPT_KEY[:12], "bat": 4180, "tx_queue_len": 0, "noise_floor": -117, "last_rssi": -72, "nb_recv": 19406, "nb_sent": 8100,
            "airtime": 6120, "uptime": 790128, "sent_flood": 7650, "sent_direct": 450, "recv_flood": 18200, "recv_direct": 1206, "full_evts": 2,
            "last_snr": 11.75, "direct_dups": 90, "flood_dups": 6372, "rx_airtime": 11960, "recv_errors": 12500}


def rpt_summary(b):
    """Kafelki stanu repeatera: probki z 24 h tego repeatera, ostatni status i lista sasiadow."""
    dev = "rpt:" + RPT_KEY[:8]
    rows = [{k: r[k] for k in ("ts", "noise", "rssi", "snr", "recv", "errors", "sent", "bat")} for r in SAMPLES if r["device"] == dev]
    last = rows[-1]["ts"] if rows else NOW
    now = last + 420
    rows = [r for r in rows if r["ts"] > now - 86400]
    return {"rows": rows, "now": now, "status": {"ts": last, "data": {"uptime": 790128}},
            "neighbours": {"ts": now - 3300, "list": [{"pubkey": key(n)[:8], "secs_ago": s, "snr": snr, "names": [n]} for n, snr, s in NEIGH]}}


def demo_search(b):
    """Wyszukiwanie w zmyslonych wiadomosciach (wszystkie slowa, bez rozrozniania wielkosci liter)."""
    words = (b.get("q") or "").lower().split()
    sender = (b.get("sender") or "").lower()
    chans = ["Public", "#bot", "#test"]
    rows = [dict(id=m["id"], ts=m["ts"], kind=m["kind"], chan=m["chan"], chan_key="k%s" % m["chan"], peer=m["peer"] or "", sender=m["sender"], text=m["text"],
                 direction=m["direction"], chan_name=chans[m["chan"]] if m["kind"] == "chan" and m["chan"] < 3 else "", peer_name=m.get("peer_name"))
            for m in MESSAGES if all(w in m["text"].lower() for w in words) and sender in (m["sender"] or "").lower()
            and (not b.get("kind") or m["kind"] == b["kind"])]
    rows.sort(key=lambda m: -m["ts"])
    return {"total": len(rows), "rows": rows[:100]}


def demo_topology(b):
    """Zmyslony graf polaczen: nasz repeater z domem, repeatery z dwoma najblizszymi sasiadami, reszta do najblizszego repeatera."""
    pts = [n for n in NODES if n.get("lat")]
    reps = [n for n in pts if n["type"] in (2, 3)]
    me = "me"
    nodes = {me: {"key": me, "name": "Me (my radios)", "type": 0, "lat": HOME[0], "lon": HOME[1], "through": 0, "cut": 0, "deg": 0}}
    for n in pts:
        nodes[n["key"]] = {"key": n["key"], "name": n["name"], "type": n["type"], "lat": n["lat"], "lon": n["lon"], "through": 0, "cut": 0, "deg": 0}
    edges = {}

    def link(a, c, n, snr=None):
        edges[tuple(sorted((a, c)))] = {"a": a, "b": c, "n": n, "snr": snr}

    near = lambda n, pool, k: sorted((x for x in pool if x["key"] != n["key"]), key=lambda x: (x["lat"] - n["lat"]) ** 2 + (x["lon"] - n["lon"]) ** 2)[:k]
    hill = BYNAME["Demo-Hill-RPT"]
    link(me, hill["key"], 900, 9.5)
    for r in reps:
        for o in near(r, reps, 2):
            link(r["key"], o["key"], R.randint(12, 400), round(R.uniform(-8, 10), 1))
    for n in pts:
        if n["type"] not in (2, 3):
            link(n["key"], near(n, reps, 1)[0]["key"], R.randint(3, 60), round(R.uniform(-9, 9), 1))
    adj = {}
    for e in edges.values():
        adj.setdefault(e["a"], set()).add(e["b"])
        adj.setdefault(e["b"], set()).add(e["a"])

    def reach(skip=None):
        seen, todo = {me}, [me]
        while todo:
            for y in adj.get(todo.pop(), ()):
                if y != skip and y not in seen:
                    seen.add(y)
                    todo.append(y)
        return seen

    base = reach()
    for k, nd in nodes.items():
        nd["deg"] = len(adj.get(k, ()))
        if nd["type"] in (2, 3):
            nd["through"] = sum(e["n"] for e in edges.values() if k in (e["a"], e["b"])) * 2
            nd["cut"] = len(base) - len(reach(k)) - 1 if k in base else 0
    return {"nodes": [v for k, v in nodes.items() if k in adj], "edges": list(edges.values()), "paths": 4210, "days": 7, "min_n": 3, "ref": {"lat": HOME[0], "lon": HOME[1]}}


def demo_coverage(b):
    """Wymyslony zasieg odbioru: pierwsze wezly z pozycja, SNR i liczba pakietow malejace z odlegloscia."""
    rows = [n for n in NODES if n.get("lat") and n.get("dist") is not None][:9]
    out = [{"key": n["key"], "name": n["name"], "type": n["type"], "n": max(3, int(400 / (1 + n["dist"]))), "snr_best": round(12 - n["dist"] * 1.1, 1),
            "snr_avg": round(10 - n["dist"] * 1.1, 1), "rssi_best": -70, "last": NOW - 600, "direct": n["dist"] < 5, "lat": n["lat"], "lon": n["lon"],
            "dist": n["dist"], "az": n.get("az", 0)} for n in rows]
    return {"nodes": out, "nopos": [], "ref": {"lat": HOME[0], "lon": HOME[1]}, "mark": None, "from": NOW - 7 * 86400, "to": NOW}


OPS = {
    "coverage": demo_coverage, "coverage_mark_set": lambda b: NOW,
    "state": lambda b: {"devices": DEVICES, "rpt_name": "Demo-Hill-RPT", "bot_channel": 1, "home": {"lat": HOME[0], "lon": HOME[1]}},
    "messages": lambda b: [m for m in MESSAGES if (b.get("kind") != "chan" or (m["kind"] == "chan" and m["chan"] == b.get("chan", 0)))
                           and (b.get("kind") != "dm" or (m["kind"] == "dm" and m["peer"].startswith(b.get("peer") or "~")))],
    "dm_peers": lambda b: PEERS, "contacts": lambda b: CONTACTS, "pending_list": lambda b: PENDING,
    "nodes": lambda b: {"nodes": NODES, "in_radio": len(CONTACTS), "max": 350, "last_sync": NOW, "adverts": {"seen": 120, "ok": 120, "bad": 0}},
    "channels_known": lambda b: [{"secret": key(n)[:32], "name": n, "slot": i if i < 3 else None, "on_radio": i < 3} for i, n in enumerate(["Public", "#bot", "#test", "#warsaw-chat"])],
    "channel_restore": lambda b: {"ok": True, "name": "#warsaw-chat", "slot": 3},
    "channel_add": lambda b: {"ok": True, "name": b.get("name", ""), "slot": 4},
    "contacts_config_get": lambda b: {"name": "DemoNode", "device": b.get("device"), "contacts": 21 if b.get("device") == "a" else 160, "max_contacts": 350 if b.get("device") == "a" else 160, "favourites": 5,
                                      "channels": 3, "max_channels": 40, "uptime": 93784, "manual_add": b.get("device") != "a",
                                      "autoadd": {"config": 7 if b.get("device") == "a" else 2, "max_hops": 0 if b.get("device") == "a" else 8,
                                                  "flags": {"overwrite": b.get("device") == "a", "chat": True, "repeater": b.get("device") == "a", "room": False, "sensor": False}}},
    "contacts_config_set": lambda b: {"name": "DemoNode", "device": b.get("device"), "contacts": 21, "max_contacts": 350, "favourites": 5, "channels": 3, "max_channels": 40, "uptime": 93790,
                                      "manual_add": bool(b.get("manual_add")), "autoadd": {"config": 10, "max_hops": int(b.get("max_hops") or 0), "flags": b.get("flags") or {}}},
    "radio_events": lambda b: [
        {"id": 5, "ts": NOW - 300, "device": "b", "kind": "restored", "data": {"name": "Alice", "key": "aabbccddeeff", "verified": False}},
        {"id": 7, "ts": NOW - 3598, "device": "b", "kind": "reset_suspected", "data": {"fields": ["name", "position"], "channels": 1, "contacts": 12}},
        {"id": 6, "ts": NOW - 3599, "device": "b", "kind": "settings_changed", "data": {"changes": [{"field": "position", "old": [52.3247, 21.0882], "new": [0, 0]}, {"field": "name", "old": "DemoNode", "new": "MeshCore-1234"}]}},
        {"id": 4, "ts": NOW - 3600, "device": "b", "kind": "channels_gone", "data": {"names": ["#bot"], "before": 3, "total": 2}},
        {"id": 3, "ts": NOW - 3601, "device": "b", "kind": "contacts_gone", "data": {"count": 12, "before": 40, "total": 28, "names": ["Bob", "Charlie", "Old-Mill-RPT"], "fav_names": ["Bob", "Charlie"], "fav_count": 2}},
        {"id": 2, "ts": NOW - 3602, "device": "b", "kind": "restarted", "data": {"previous": 93000, "uptime": 40}},
        {"id": 1, "ts": NOW - 7200, "device": "a", "kind": "radio_deleted", "data": {"name": "Far-Peak-RPT", "key": "112233445566"}}],
    "radio_history": lambda b: [],
    "positions_fill": lambda b: {"looked_up": 4, "found": 3, "written": 2, "fav_skipped": 1, "names": ["Old-Mill-RPT", "Quarry-RPT"], "missing": 5},
    "lookup_setting": lambda b: {"enabled": bool(b.get("enabled"))},
    "update_status": lambda b: {"version": "1.0.0", "can_apply": True, "result": {"ok": True, "sha": "7c1e9b2a4d05f83e6a1b", "exit": 0, "at": int(NOW) - 86400, "log_tail": []}},
    "update_check": lambda b: {"status": "available", "version": "1.0.0", "changed": ["server.py", "web/index.html", "web/map.js"], "missing": ["updater.py"], "same": 22,
                               "latest": {"sha": "9f3a1c7e5b2d4a60c8e1", "date": "2026-12-07T10:15:00Z", "message": "Demo: nowa funkcja"},
                               "log": [{"sha": "9f3a1c7", "date": "2026-12-07", "msg": "Demo: nowa funkcja"}, {"sha": "e7fdaa3", "date": "2026-12-06", "msg": "Mapa: nazwy punktow trasy zawsze widoczne"}],
                               "git": False, "can_apply": True, "checked": int(NOW)},
    "contacts_sync": lambda b: {"in_radio": len(CONTACTS), "max": 350, "pruned": 0, "complete": True, "known": len(NODES)},
    "contact_readd": lambda b: {"ok": True, "name": next((n["name"] for n in NODES if n["key"] == b.get("key")), "?"), "removed": None},
    "rpt_list": lambda b: [dict(c, poll_min=30 if c["name"] == "Demo-Hill-RPT" else 0) for c in CONTACTS if c["type"] in (2, 3)],
    "settings_get": settings, "backup_list": lambda b: [
        {"file": "heltec_v4_20261201_193000.json", "created": "2026-12-01 19:30:00", "device": "Heltec V4", "kind": "companion", "contacts": 24, "has_key": False, "size": 9000},
        {"file": "rpt_Demo-Hill-RPT_20261205_175237.json", "created": "2026-12-05 17:52:37", "device": "Demo-Hill-RPT", "kind": "repeater", "contacts": 0, "has_key": False, "size": 900}],
    "samples": lambda b: {"rows": [s for s in SAMPLES if s["ts"] > NOW - float(b.get("hours", 24)) * 3600 and (not b.get("device") or s["device"] == b["device"])], "names": NAMES},
    "msg_search": demo_search, "topology": demo_topology,
    "unread": lambda b: {"counts": {}, "mentions": {}}, "conv_open": lambda b: {"since": NOW},
    "rxlog": lambda b: RXLOG[:int(b.get("limit", 300))],
    "rxlog_stats": lambda b: [{"device": "a", "n": 1210, "snr": 6.4, "rssi": -88.0}, {"device": "b", "n": 1105, "snr": 6.9, "rssi": -91.0}],
    "tests": lambda b: TESTS, "devices_scan": lambda b: [{"name": "MeshCore-DemoNode", "address": "AA:BB:CC:00:11:44", "rssi": -61, "known": False}],
    "remote_status": lambda b: {"active": False, "mode": "quick", "url": None, "started": None, "expires": None, "has_password": True, "totp": True,
                                "safe": True, "installed": True, "sessions": 0, "hostname": "", "has_token": False, "auto_stop_min": 120, "error": "", "log": []},
    "contact_uri": lambda b: (lambda u: {"name": "DemoNode", "uri": u, "svg": qr(u)})("meshcore://contact/add?name=DemoNode&public_key=" + key("demo") + "&type=1"),
    "qr": lambda b: {"svg": qr(b["text"])}, "rpt_status": status, "rpt_summary": rpt_summary, "rpt_neighbours": neighbours, "ping": ping, "trace": trace,
    "rpt_config_read": lambda b: {"values": CONFIG, "file": "rpt_Demo-Hill-RPT_demo.json"},
    "contact_raw": lambda b: {"out_path_len": 2, "path_resolved": [{"hash": key(n)[:4], "names": [n]} for n in ("Demo-Hill-RPT", "North-Ridge-RPT")]},
}


async def api(request):
    op = request.match_info["op"]
    try:
        body = await request.json() if request.can_read_body else {}
    except Exception:
        body = {}
    f = OPS.get(op)
    if f is None:
        return web.json_response({"ok": True, "data": True})  # operacje zapisujace sa w demo bez skutku
    r = f(body)
    if asyncio.iscoroutine(r):
        r = await r
    return web.json_response({"ok": True, "data": r})


async def ws(request):
    w = web.WebSocketResponse()
    await w.prepare(request)
    async for _ in w:
        pass
    return w


def main():
    app = web.Application()
    page = lambda name: (lambda request: web.FileResponse(os.path.join(WEB, name), headers={"Cache-Control": "no-store"}))
    app.add_routes([web.get("/", page("index.html")), web.get("/login", page("login.html")), web.get("/favicon.svg", page("favicon.svg")), web.get("/favicon.ico", page("favicon.svg")),
                    web.get("/ws", ws), web.post("/api/{op}", api), web.static("/static", WEB)])
    print(f"Demo (zmyslone dane): http://127.0.0.1:{PORT}")
    web.run_app(app, host="127.0.0.1", port=PORT, print=None)


if __name__ == "__main__":
    main()
