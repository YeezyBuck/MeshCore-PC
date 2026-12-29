"""MeshCore PC - lokalny klient (BLE) z interfejsem w przegladarce.

Uruchomienie: start.bat  ->  http://127.0.0.1:8765
Wszystkie dane (historia, ustawienia, kopie) zostaja w folderze data/. Nic nie wychodzi poza komputer.
"""
import asyncio, collections, glob, hashlib, ipaddress, json, math, os, random, re, shutil, sqlite3, subprocess, sys, time, traceback
import aiohttp
from aiohttp import web, WSMsgType
from meshcore import MeshCore, EventType
from remote import Remote, IS_REMOTE, PUBLIC_PATHS, ts_status, ts_set_https, ts_install, ts_remove
from i18n import tr, set_from_request
import updater

BASE = os.path.dirname(os.path.abspath(__file__))
from migrate import APP_VERSION, DEFAULT_CONFIG, NewerData, open_db, resolve_data_dir
DATA = resolve_data_dir(BASE)  # MESHCORE_DATA, plik datadir.txt albo <program>/data
WEB = os.path.join(BASE, "web")
BACKUPS = os.path.join(DATA, "backups")
os.makedirs(BACKUPS, exist_ok=True)
CONFIG_PATH = os.path.join(DATA, "config.json")
DB_PATH = os.path.join(DATA, "mesh.db")


def load_config():
    if not os.path.exists(CONFIG_PATH):
        save_config(DEFAULT_CONFIG)
        return json.loads(json.dumps(DEFAULT_CONFIG))
    with open(CONFIG_PATH, encoding="utf-8") as f:
        cfg = json.load(f)
    for k, v in DEFAULT_CONFIG.items():
        cfg.setdefault(k, v)
    for d in cfg["devices"]:
        d.setdefault("enabled", True)
    return cfg


def save_config(cfg=None):
    with open(CONFIG_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg or CFG, f, indent=2, ensure_ascii=False)


CFG = load_config()
if os.environ.get("MESHCORE_PORT"):
    CFG["port"] = int(os.environ["MESHCORE_PORT"])
REMOTE = Remote(BASE, DATA, CFG["port"])
# adres nasluchu: domyslnie tylko ten komputer; na serwerze w sieci lokalnej np. MESHCORE_HOST=0.0.0.0 (albo "host" w config.json)
HOST = os.environ.get("MESHCORE_HOST") or CFG.get("host") or "127.0.0.1"
LAN_OPEN = os.environ.get("MESHCORE_LAN_OPEN") == "1"  # swiadoma decyzja: siec lokalna bez logowania

# ---------------------------------------------------------------- baza (schemat i migracje: migrate.py)
try:
    db = open_db(DB_PATH)
except NewerData as e:
    raise SystemExit("Dane w " + DATA + " pochodza z nowszej wersji programu (" + str(e) + "). Zaktualizuj program.")
db.create_function("ulower", 1, lambda x: x.lower() if isinstance(x, str) else x, deterministic=True)  # LIKE bez rozrozniania polskich liter


def now():
    return time.time()


# ---------------------------------------------------------------- baza wezlow (wszystko, co kiedykolwiek uslyszano)
ADV_STATS = {"seen": 0, "ok": 0, "bad": 0}
_last_commit = [0.0]


def verify_advert(payload):
    """Anons MeshCore: klucz(32) + znacznik czasu(4) + podpis(64) + dane. Podpis Ed25519 obejmuje klucz, czas i dane."""
    if not payload or len(payload) < 101:
        return False
    try:
        from Crypto.Signature import eddsa
        key = eddsa.import_public_key(bytes(payload[:32]))
        eddsa.new(key, "rfc8032").verify(bytes(payload[:36]) + bytes(payload[100:]), bytes(payload[36:100]))
        return True
    except (ValueError, TypeError):
        return False


def valid_pos(lat, lon):
    return lat is not None and lon is not None and (lat or lon) and -90 <= lat <= 90 and -180 <= lon <= 180


def node_upsert(key, name=None, typ=None, lat=None, lon=None, adv_ts=None, flags=None, air=False):
    """Dopisuje lub aktualizuje wezel w bazie programu. Starszy anons (powtorka) nie nadpisuje nowszych danych."""
    key = str(key).lower()
    if len(key) != 64 or key in own_keys():
        return
    t = now()
    name = re.sub(r"[\x00-\x1f\x7f]", "", name or "").strip()[:40]
    pos = valid_pos(lat, lon)
    row = db.execute("select name,type,lat,lon,adv_ts,last_seen,heard,flags from nodes where key=?", (key,)).fetchone()
    if row is None:
        db.execute("insert into nodes(key,name,type,lat,lon,first_seen,last_seen,adv_ts,flags,heard) values(?,?,?,?,?,?,?,?,?,?)",
                   (key, name, typ, lat if pos else None, lon if pos else None, t, t, adv_ts or 0, flags or 0, 1 if air else 0))
    else:
        o_name, o_type, o_lat, o_lon, o_ts, o_seen, o_heard, o_flags = row
        newer = adv_ts is None or adv_ts > (o_ts or 0) or t - (o_seen or 0) > 3 * 86400  # zegar wezla moze sie cofnac
        if newer:
            db.execute("update nodes set name=?, type=?, lat=?, lon=?, adv_ts=?, last_seen=?, heard=?, flags=? where key=?",
                       (name or o_name, typ if typ is not None else o_type, lat if pos else o_lat, lon if pos else o_lon,
                        adv_ts or o_ts or 0, t, (o_heard or 0) + (1 if air and (adv_ts or 0) != (o_ts or 0) else 0),
                        flags if flags is not None else o_flags, key))
        else:
            db.execute("update nodes set last_seen=? where key=?", (t, key))
    if pos and air:  # pozycja z anonsu z poprawnym podpisem zastepuje dane pobrane z zewnatrz
        db.execute("update nodes set pos_src=null where key=?", (key,))
    if t - _last_commit[0] > 5:
        db.commit()
        _last_commit[0] = t


LITESCOPE_API = "https://litescope.riko.dev/api/nodes/"
LITESCOPE_ROLES = {"companion": 1, "chat": 1, "repeater": 2, "room": 3, "room_server": 3, "sensor": 4}
_last_lookup = [0.0]


async def litescope_lookup(key):
    """Publiczne dane wezla z Litescope (nazwa, rola, pozycja) po kluczu publicznym; None, gdy nie znaleziono.
    To dane z zewnatrz i bez naszej kontroli podpisu, wiec pozycje oznaczamy w bazie jako pochodzaca z Litescope."""
    key = str(key).lower()
    if not re.fullmatch(r"[0-9a-f]{64}", key):
        raise ValueError(tr("niepoprawny klucz publiczny"))
    wait = 0.6 - (time.time() - _last_lookup[0])  # grzeczne tempo wobec cudzego serwera
    if wait > 0:
        await asyncio.sleep(wait)
    _last_lookup[0] = time.time()
    try:
        async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=15), headers={"User-Agent": "MeshCore-PC-node-lookup"}) as s:
            async with s.get(LITESCOPE_API + key) as r:
                if r.status == 404:
                    return None
                if r.status != 200:
                    raise ValueError(tr("Litescope odpowiedział błędem {code}", code=r.status))
                j = await r.json(content_type=None)
    except (aiohttp.ClientError, asyncio.TimeoutError) as e:
        raise ValueError(tr("brak połączenia z Litescope: {why}", why=e or type(e).__name__))
    if not isinstance(j, dict) or str(j.get("pubKey", "")).lower() != key:
        return None
    lat, lon = j.get("lat"), j.get("lon")
    return {"key": key, "name": re.sub(r"[\x00-\x1f\x7f]", "", str(j.get("name") or "")).strip()[:40] or None,
            "type": LITESCOPE_ROLES.get(str(j.get("role") or "").lower()), "lat": lat if valid_pos(lat, lon) else None,
            "lon": lon if valid_pos(lat, lon) else None, "has_position": bool(valid_pos(lat, lon)), "last_seen": j.get("lastSeen")}


def apply_lookup(info):
    """Wpisuje do bazy wezlow to, czego tam brakuje (nazwa, typ, pozycja); niczego, co juz znamy z anonsow, nie nadpisuje."""
    key = info["key"]
    row = db.execute("select name,type,lat,lon from nodes where key=?", (key,)).fetchone()
    if row is None:
        db.execute("insert into nodes(key,name,type,lat,lon,first_seen,last_seen,adv_ts,flags,heard,pos_src) values(?,?,?,?,?,?,?,0,0,0,?)",
                   (key, info.get("name") or "", info.get("type"), info.get("lat"), info.get("lon"), now(), now(), "litescope" if info["has_position"] else None))
        db.commit()
        return bool(info["has_position"])
    o_name, o_type, o_lat, o_lon = row
    set_pos = info["has_position"] and not valid_pos(o_lat, o_lon)
    db.execute("update nodes set name=?, type=?, lat=?, lon=?, pos_src=case when ? then 'litescope' else pos_src end where key=?",
               (o_name or info.get("name") or "", o_type if o_type else info.get("type"), info["lat"] if set_pos else o_lat, info["lon"] if set_pos else o_lon, 1 if set_pos else 0, key))
    db.commit()
    return set_pos


def channel_upsert(secret, name):
    """Zapamietuje kanal (klucz + nazwa) w bazie programu. Zwraca True, gdy kanal byl nowy."""
    secret = str(secret or "").lower()
    if not name or len(secret) != 32 or secret == "0" * 32:
        return False
    t = now()
    row = db.execute("select name from channels where secret=?", (secret,)).fetchone()
    if row is None:
        db.execute("insert into channels(secret,name,first_seen,last_seen) values(?,?,?,?)", (secret, name, t, t))
        return True
    db.execute("update channels set name=?, last_seen=? where secret=?", (name, t, secret))
    return False


EVENT_KEEP = 500
STATE_KEEP = 60


def radio_event(device_id, kind, data=None):
    """Zapisuje zdarzenie radia (np. zniknal kontakt, radio sie zrestartowalo); zostaje ostatnie EVENT_KEEP na urzadzenie."""
    t = now()
    db.execute("insert into radio_events(ts,device,kind,data) values(?,?,?,?)", (t, device_id, kind, json.dumps(data or {}, ensure_ascii=False)))
    db.execute("delete from radio_events where device=? and id not in (select id from radio_events where device=? order by id desc limit ?)",
               (device_id, device_id, EVENT_KEEP))
    db.commit()
    return {"ts": t, "device": device_id, "kind": kind, "data": data or {}}


def node_name_for(prefix):
    row = db.execute("select name from nodes where key like ? limit 1", (str(prefix).lower() + "%",)).fetchone()
    return (row[0] if row and row[0] else str(prefix)[:8])


# bity auto-dodawania kontaktow (firmware companion od 1.14): nadpisywanie najstarszych i typy wezlow
AUTOADD_BITS = (("overwrite", 1), ("chat", 2), ("repeater", 4), ("room", 8), ("sensor", 16))


def autoadd_flags(n):
    return {k: bool(int(n or 0) & b) for k, b in AUTOADD_BITS}


def own_keys():
    return {str(d.mc.self_info.get("public_key", "")).lower() for d in devices.values() if d.mc and getattr(d.mc, "self_info", None)}


def hav(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    d = 2 * r * math.asin(math.sqrt(a))
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return d, (math.degrees(math.atan2(y, x)) + 360) % 360


# ---------------------------------------------------------------- WebSocket
clients = set()


async def broadcast(obj):
    data = json.dumps(obj, ensure_ascii=False, default=str)
    for ws in list(clients):
        try:
            await ws.send_str(data)
        except Exception:
            clients.discard(ws)


def packet_hash8(p):
    """Hash pakietu MeshCore (jak na analyzer.letsmesh.net): SHA-256(typ [+ path_len dla TRACE] + payload), 8 bajtow."""
    try:
        payload = p.get("pkt_payload")
        ptype = p.get("payload_type")
        if not isinstance(payload, (bytes, bytearray)) or ptype is None:
            return None
        h = hashlib.sha256()
        h.update(bytes([int(ptype)]))
        if int(ptype) == 9:
            h.update(bytes([int(p.get("path_len") or 0)]))
        h.update(bytes(payload))
        return h.digest()[:8].hex().upper()
    except Exception:
        return None


def split_sender(text):
    m = re.match(r"^(.{1,40}?): (.*)$", text, re.S)
    return (m.group(1), m.group(2)) if m else ("", text)


async def store_message(dev_id, kind, chan, peer, sender, text, hops, snr, direction, sender_ts, info=None):
    dkey = f"{kind}|{chan}|{peer if kind == 'dm' else ''}|{sender_ts}|{sender}|{text}|{direction}"
    me = identity_of(dev_id) if kind == "dm" else None  # rozmowy prywatne naleza do klucza; kanaly sa wspolne
    if me:
        dkey += "|" + me
    ck = channel_key_of(dev_id, chan) if kind == "chan" else None
    if ck:  # ten sam kanal bywa w roznych radiach pod roznymi numerami
        dkey = f"chan|k{ck}||{sender_ts}|{sender}|{text}|{direction}"
    row = db.execute("select id, devices, info from messages where dkey=?", (dkey,)).fetchone()
    if row:
        if kind == "chan" and direction == "in":
            rx_seen(row[0], dev_id, hops, snr)  # drugie radio uslyszalo te sama wiadomosc: pamietamy jego odczyt (dla bota)
        devs = set(filter(None, (row[1] or "").split(",")))
        if dev_id not in devs:
            devs.add(dev_id)
            db.execute("update messages set devices=? where id=?", (",".join(sorted(devs)), row[0]))
            db.commit()
        if info and not row[2]:  # drugie radio dopasowalo trase, ktorej pierwsze nie znalazlo
            db.execute("update messages set info=? where id=?", (json.dumps(info, ensure_ascii=False), row[0]))
            db.commit()
            await broadcast({"type": "msg_info", "id": row[0], "info": info})
        return None
    via = dev_id if direction == "out" else None
    cur = db.execute(
        "insert into messages(ts,dkey,kind,chan,peer,sender,text,hops,snr,direction,devices,via,info,me,chan_key) values(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (now(), dkey, kind, chan, peer, sender, text, hops, snr, direction, dev_id, via,
         json.dumps(info, ensure_ascii=False) if info else None, me, ck))
    db.commit()
    msg = dict(id=cur.lastrowid, ts=now(), kind=kind, chan=chan, peer=peer, sender=sender, text=text,
               hops=hops, snr=snr, direction=direction, devices=dev_id, via=via, status=None, info=info or None, me=me, chan_key=ck)
    await broadcast({"type": "message", "msg": msg})
    if kind == "chan" and direction == "in":
        rx_seen(msg["id"], dev_id, hops, snr)
        asyncio.create_task(bot_on_message(msg))
    return msg


BOT_FRESH_S = 180  # radio bota przyjmuje tylko wiadomosci nie starsze (wg znacznika nadawcy) niz tyle sekund


RX_SEEN = {}  # id wiadomosci kanalowej -> {radio: (hopy, snr)}; ostatnie kilkaset, dla bota


def rx_seen(mid, dev_id, hops, snr):
    RX_SEEN.setdefault(mid, {})[dev_id] = (hops, snr)
    while len(RX_SEEN) > 300:
        RX_SEEN.pop(next(iter(RX_SEEN)))


def identity_of(dev_id):
    """Tozsamosc radia (poczatek klucza publicznego); radia z tym samym kluczem to jedna tozsamosc. None = jeszcze nieznana."""
    d = devices.get(dev_id)
    me = getattr(d, "me", None)
    return me() if callable(me) else None


def claim_messages(dev_id, me):
    """Rozmowy zapisane przed rozdzieleniem na klucze: przypisujemy je kluczowi radia, ktore je odbieralo lub wyslalo.
    Wpisy po radiach, ktorych juz nie ma na liscie, ida razem z nimi. Nowe radio (bez historii) niczego nie przejmuje."""
    rows = [(i, set(filter(None, (devs or "").split(",")))) for i, devs in
            db.execute("select id, devices from messages where kind='dm' and me is null")]
    if not any(dev_id in devs for _, devs in rows):
        return 0
    known = set(devices) | {x["id"] for x in CFG["devices"]}
    ids = [i for i, devs in rows if dev_id in devs or not (devs & known)]
    db.executemany("update messages set me=? where id=?", [(me, i) for i in ids])
    db.commit()
    return len(ids)


# ---------------------------------------------------------------- zasieg odbioru
COV_MAX_KM = 60       # bezposredni sasiad dalej niz to jest malo prawdopodobny: nie dopasowujemy po skrocie
_cov_nodes = {"t": 0.0, "rows": []}


def cov_candidates():
    """Wezly, ktore moga przekazywac floody (repeatery i pokoje) i maja pozycje."""
    if now() - _cov_nodes["t"] > 300:
        _cov_nodes["rows"] = db.execute("select key, lat, lon from nodes where type in (2,3) and lat is not null and lon is not null").fetchall()
        _cov_nodes["t"] = now()
    return _cov_nodes["rows"]


def own_identities():
    return {x for x in (getattr(d, "me", lambda: None)() for d in devices.values()) if x}


def cov_source(j, ref, own=()):
    """Od kogo bezposrednio usłyszelismy pakiet: (klucz, czy_zero_hop) albo None.
    Zero-hop anons niesie klucz nadawcy. Przy flood nadawca to ostatni repeater na trasie (skrot 1-3 B): przyjmujemy go tylko
    wtedy, gdy wsrod repeaterow w rozsadnej odleglosci pasuje dokladnie jeden. Cudzy skrot bez jednoznacznego wskazania pomijamy."""
    route, plen = str(j.get("route_typename") or ""), j.get("path_len")
    if str(j.get("payload_typename")) == "ADVERT" and j.get("adv_key") and plen == 0:
        key = str(j["adv_key"]).lower()
        return None if key[:12] in own else (key, True)
    path = str(j.get("path") or "").lower()
    if route in ("FLOOD", "TC_FLOOD") and plen and path:
        hs = max(1, int(j.get("path_hash_size") or 1)) * 2
        last = path[-hs:]
        if len(last) < hs or not re.fullmatch(r"[0-9a-f]+", last):
            return None
        hits = [k for k, la, lo in cov_candidates()
                if k.startswith(last) and k[:12] not in own and (not ref or hav(ref["lat"], ref["lon"], la, lo)[0] <= COV_MAX_KM)]
        return (hits[0], False) if len(hits) == 1 else None
    return None


COV_KEEP_DAYS = 365


def cov_ignored():
    return set(CFG.get("coverage_ignore") or [])


def prune_coverage():
    """Statystyki starsze niz rok nie sa potrzebne do mapy ani porownan."""
    cut = time.strftime("%Y-%m-%d", time.localtime(now() - COV_KEEP_DAYS * 86400))
    n = db.execute("delete from coverage where day < ?", (cut,)).rowcount
    db.commit()
    return n


# ---------------------------------------------------------------- przechowywanie danych (housekeeping)
RETENTION_DEFAULT = {"rxlog_days": 30, "samples_days": 365}  # 0 = bez przycinania; wiadomosci, wezly, kanaly i zasieg zostaja zawsze (zasieg ma wlasny limit)
PRUNE_BATCH = 5000
PRUNE_BACKUP_MIN = 5000  # gdy naraz ma zniknac wiecej wpisow, najpierw kopia bazy (zostaja dwie ostatnie)


def retention_cfg():
    r = dict(RETENTION_DEFAULT)
    for k in r:
        try:
            v = int((CFG.get("retention") or {}).get(k, r[k]))
        except (TypeError, ValueError):
            v = r[k]
        r[k] = v if v == 0 or 1 <= v <= 3650 else r[k]
    return r


def db_backup_before_prune():
    path = os.path.join(BACKUPS, time.strftime("przed_przycinaniem_%Y%m%d_%H%M%S.db"))
    dst = sqlite3.connect(path)
    try:
        db.backup(dst)
    finally:
        dst.close()
    for f in sorted(glob.glob(os.path.join(BACKUPS, "przed_przycinaniem_*.db")))[:-2]:
        try:
            os.remove(f)
        except OSError:
            pass
    return os.path.basename(path)


async def prune_old():
    """Kasuje stare wpisy dziennika odbioru i pomiarow wg okresow przechowywania (porcjami, zeby nie blokowac programu)."""
    r = retention_cfg()
    out = {"rxlog": 0, "samples": 0, "backup": None}
    plan = []
    for table, days in (("rxlog", r["rxlog_days"]), ("samples", r["samples_days"])):
        if days:
            cut = now() - days * 86400
            n = db.execute(f"select count(*) from {table} where ts < ?", (cut,)).fetchone()[0]
            if n:
                plan.append((table, cut, n))
    if sum(p[2] for p in plan) >= PRUNE_BACKUP_MIN:
        out["backup"] = db_backup_before_prune()
    for table, cut, _ in plan:
        while True:
            n = db.execute(f"delete from {table} where rowid in (select rowid from {table} where ts < ? limit ?)", (cut, PRUNE_BATCH)).rowcount
            db.commit()
            out[table] += n
            if n < PRUNE_BATCH:
                break
            await asyncio.sleep(0)
    CFG["retention_last"] = {"ts": now(), **out}
    save_config()
    return out


def db_overview():
    page = db.execute("pragma page_size").fetchone()[0]
    pages = db.execute("pragma page_count").fetchone()[0]
    free = db.execute("pragma freelist_count").fetchone()[0]
    tabs = [x[0] for x in db.execute("select name from sqlite_master where type='table' and name not like 'sqlite_%' order by name")]
    owner = {x[0]: x[1] for x in db.execute("select name, tbl_name from sqlite_master where type='index'")}
    exact, size = False, {}
    try:  # dbstat bywa niedostepny (zalezy od kompilacji SQLite): wtedy szacujemy z dlugosci danych
        for name, b in db.execute("select name, sum(pgsize) from dbstat group by name"):
            t = owner.get(name, name)
            size[t] = size.get(t, 0) + (b or 0)
        exact = True
    except sqlite3.Error:
        size = {}
    rows = []
    for t in tabs:
        cols = [x[1] for x in db.execute(f"pragma table_info({t})")]
        n = db.execute(f"select count(*) from {t}").fetchone()[0]
        oldest = newest = None
        tc = "ts" if "ts" in cols else "first_seen" if "first_seen" in cols else None
        if n and tc:
            oldest, newest = db.execute(f"select min({tc}), max({tc}) from {t}").fetchone()
        elif n and "day" in cols:
            lo, hi = db.execute("select min(day), max(day) from coverage").fetchone()
            oldest, newest = (time.mktime(time.strptime(lo, "%Y-%m-%d")), time.mktime(time.strptime(hi, "%Y-%m-%d"))) if lo and hi else (None, None)
        payload = 0
        if not exact and n:
            payload = db.execute(f"select sum({'+'.join(f'coalesce(length({c}),0)+4' for c in cols)}) from {t}").fetchone()[0] or 0
        rows.append({"name": t, "rows": n, "bytes": size.get(t, 0) if exact else payload, "oldest": oldest, "newest": newest})
    if not exact:  # szacunek: udzial danych tabeli w zajetych stronach pliku
        tot = sum(r["bytes"] for r in rows) or 1
        used = (pages - free) * page
        for r in rows:
            r["bytes"] = int(r["bytes"] / tot * used)
    rows.sort(key=lambda r: -r["bytes"])
    wal = os.path.getsize(DB_PATH + "-wal") if os.path.exists(DB_PATH + "-wal") else 0
    return {"file": os.path.getsize(DB_PATH), "wal": wal, "reclaimable": free * page, "exact": exact, "tables": rows, "retention": retention_cfg(),
            "last": CFG.get("retention_last"), "disk_free": shutil.disk_usage(DATA).free}


def cov_add(dev_id, key, ts, snr, rssi, direct):
    if snr is None or key[:12] in cov_ignored():
        return
    day = time.strftime("%Y-%m-%d", time.localtime(ts))
    db.execute("insert into coverage(device,key,day,n,snr_max,snr_sum,rssi_max,last,direct) values(?,?,?,?,?,?,?,?,?) "
               "on conflict(device,key,day) do update set n=n+1, snr_max=max(snr_max,excluded.snr_max), snr_sum=snr_sum+excluded.snr_sum, "
               "rssi_max=max(coalesce(rssi_max,-999),coalesce(excluded.rssi_max,-999)), last=excluded.last, direct=max(direct,excluded.direct)",
               (dev_id, key, day, 1, snr, snr, rssi if rssi else None, ts, 1 if direct else 0))


_cov_adv = {}  # (zrodlo, klucz) -> czas ostatniego zapisanego anonsu sasiada, zeby ten sam anons nie liczyl sie przy kazdym odczycie


def record_rpt_neighbours(dev_id, rpt_key, resp):
    """Lista sasiadow repeatera (SNR anonsow zero-hop, ktore on sam slyszal) trafia do statystyk zasiegu jako zrodlo rpt:<klucz>."""
    src = "rpt:" + str(rpt_key)[:8]
    t = now()
    for n in (resp.get("neighbours") or []) if isinstance(resp, dict) else []:
        pre = str(n.get("pubkey") or "").lower()
        if len(pre) < 6 or n.get("snr") is None:
            continue
        hits = [r[0] for r in db.execute("select key from nodes where key like ? and type in (2,3)", (pre + "%",))]
        if len(hits) != 1:
            continue
        adv = t - float(n.get("secs_ago") or 0)
        if abs(adv - _cov_adv.get((src, hits[0]), 0)) < 120:
            continue
        _cov_adv[(src, hits[0])] = adv
        cov_add(src, hits[0], adv, float(n["snr"]), None, True)
    db.commit()


async def backfill_coverage():
    """Jednorazowo: statystyki zasiegu z dotychczasowego dziennika odbioru (wiersze obciete do 600 znakow czytamy po polach)."""
    if CFG.get("coverage_backfill"):
        return
    ref, own, n = CFG.get("home"), own_identities(), 0
    rows = db.execute("select ts, device, snr, rssi, info from rxlog order by ts").fetchall()
    for i, (ts, dev, snr, rssi, info) in enumerate(rows):
        try:
            j = json.loads(info)
        except ValueError:
            j = {}
            for k in ("route_typename", "payload_typename", "path", "adv_key"):
                m = re.search(r'"%s": "([^"]*)"' % k, info or "")
                if m:
                    j[k] = m.group(1)
            for k in ("path_len", "path_hash_size"):
                m = re.search(r'"%s": (\d+)' % k, info or "")
                if m:
                    j[k] = int(m.group(1))
        src = cov_source(j, ref, own)
        if src:
            cov_add(dev, src[0], ts, snr, rssi, src[1])
            n += 1
        if i % 2000 == 1999:
            db.commit()
            await asyncio.sleep(0)
    db.commit()
    CFG["coverage_backfill"] = True
    save_config()
    print(f"zasieg: z dziennika odbioru uzupelniono {n} wpisow")


def channel_id(secret):
    """Krotki, niejawny identyfikator kanalu liczony z jego klucza (klucz nie trafia na strone)."""
    secret = str(secret or "").lower()
    if len(secret) != 32 or secret == "0" * 32:
        return ""
    return hashlib.sha256(bytes.fromhex(secret)).hexdigest()[:12]


def channel_key_of(dev_id, slot):
    d = devices.get(dev_id)
    ids = getattr(d, "chan_ids", None) or []
    return ids[slot] if isinstance(slot, int) and 0 <= slot < len(ids) and ids[slot] else None


def claim_channel_messages(dev_id, ids):
    """Wiadomosci kanalowe sprzed tej zmiany maja tylko numer miejsca: przypisujemy je do kanalu wg ukladu radia,
    ktore je odebralo (wpisy po radiach, ktorych juz nie ma na liscie, wg tego samego ukladu)."""
    rows = [(i, slot, set(filter(None, (devs or "").split(",")))) for i, slot, devs in
            db.execute("select id, chan, devices from messages where kind='chan' and chan_key is null")]
    if not any(dev_id in devs for _, _, devs in rows):
        return 0
    known = set(devices) | {x["id"] for x in CFG["devices"]}
    upd = [(ids[slot], i) for i, slot, devs in rows
           if (dev_id in devs or not (devs & known)) and isinstance(slot, int) and 0 <= slot < len(ids) and ids[slot]]
    db.executemany("update messages set chan_key=? where id=?", upd)
    db.commit()
    return len(upd)


def set_slot(d, idx, name, secret_hex):
    """Aktualizuje pamiec programu o jednym miejscu kanalu w radiu."""
    for attr, val in (("chan_names", name), ("chan_ids", channel_id(secret_hex) if name else "")):
        lst = getattr(d, attr)
        lst += [""] * (idx + 1 - len(lst))
        lst[idx] = val


def remember_channels(d, chans):
    names = [c["name"] for c in chans]
    ids = [channel_id(c["secret"]) if c["name"] else "" for c in chans]
    while names and not names[-1]:
        names.pop()
        ids.pop()
    d.chan_names, d.chan_ids = names, ids
    entry = next((x for x in CFG["devices"] if x["id"] == d.id), None)
    if entry is not None and entry.get("chan_ids") != ids:
        entry["chan_ids"] = ids
        save_config()


def share_channel(me, secret, name, removed=0):
    """Wpis na wspolnej liscie kanalow tozsamosci (removed=1: usuniety w programie, ma zniknac ze wszystkich radiow)."""
    secret = str(secret or "").lower()
    if not me or not channel_id(secret):
        return
    db.execute("insert into shared_channels(me,secret,name,removed,ts) values(?,?,?,?,?) "
               "on conflict(me,secret) do update set name=excluded.name, removed=excluded.removed, ts=excluded.ts",
               (me, secret, name, int(removed), now()))
    db.commit()


_syncing = set()


async def sync_channels(d, chans=None):
    """Radia z tym samym kluczem maja miec te same kanaly: brakujace dopisujemy w wolne miejsca (nic nie nadpisujemy
    i nie przestawiamy), a usuniete w programie kasujemy. Przy niepewnym odczycie nie ruszamy radia."""
    me = identity_of(d.id)
    if not me or d.id in _syncing:
        return {"added": [], "removed": []}
    _syncing.add(d.id)
    added, removed = [], []
    try:
        async with d.lock:
            if chans is None:
                chans = await read_channels(d.mc, d.max_channels)
            if any(c.get("unreliable") for c in chans):
                return {"added": [], "removed": []}
            chans = [dict(c) for c in chans]
            shared = {s: (n, r) for s, n, r in db.execute("select secret, name, removed from shared_channels where me=?", (me,))}
            fresh = False
            for c in chans:
                sec = str(c["secret"] or "").lower()
                if not c["name"] or not channel_id(sec):
                    continue
                if sec not in shared:
                    share_channel(me, sec, c["name"])
                    shared[sec] = (c["name"], 0)
                    fresh = True
                elif shared[sec][1]:
                    if ok_event(await d.mc.commands.set_channel(c["idx"], "", bytes(16))):
                        d.expected_chan_gone.add(c["name"])
                        removed.append(c["name"])
                        c["name"], c["secret"] = "", ""
            have = {str(c["secret"]).lower() for c in chans if c["name"]}
            used = {c["idx"] for c in chans if c["name"]}
            order = db.execute("select secret, name from shared_channels where me=? and removed=0 order by ts, rowid", (me,)).fetchall()
            for sec, name in order:
                if sec in have:
                    continue
                free = next((i for i in range(d.max_channels) if i not in used), None)
                if free is None:
                    break
                if free >= len(chans):  # miejsce poza odczytanym zakresem: najpierw upewniamy sie, ze jest puste
                    r = await d.mc.commands.get_channel(free)
                    if r is None or r.type == EventType.ERROR or (r.payload or {}).get("channel_name"):
                        break
                if not ok_event(await d.mc.commands.set_channel(free, name, bytes.fromhex(sec))):
                    break
                used.add(free)
                have.add(sec)
                added.append(name)
                while len(chans) <= free:
                    chans.append({"idx": len(chans), "name": "", "secret": ""})
                chans[free] = {"idx": free, "name": name, "secret": sec}
        remember_channels(d, chans)
        if added or removed:
            radio_event(d.id, "channels_synced", {"added": added, "removed": removed})
            await broadcast({"type": "channels_synced", "device": d.id, "added": added, "removed": removed})
            await d.push_status()
    finally:
        _syncing.discard(d.id)
    if fresh:  # to radio przynioslo nowy kanal: dopisujemy go pozostalym polaczonym radiom z tym samym kluczem
        await sync_peers(me, d.id)
    return {"added": added, "removed": removed}


async def sync_peers(me, skip=None):
    for x in list(devices.values()):
        if x.id != skip and x.status == "connected" and x.mc is not None and x.connected() and identity_of(x.id) == me:
            try:
                await sync_channels(x)
            except Exception:
                pass


async def set_status(mid, status, info=None):
    db.execute("update messages set status=?, info=? where id=?",
               (status, json.dumps(info, ensure_ascii=False) if info else None, mid))
    db.commit()
    await broadcast({"type": "msg_status", "id": mid, "status": status, "info": info})


def split_path(path_hex, size):
    step = max(1, int(size or 1)) * 2
    return [path_hex[i:i + step] for i in range(0, len(path_hex or ""), step)]


def summarize_echoes(entries):
    """Z ech wiadomosci (te same pkt_hash) wyciaga: ktore repeatery ja powtorzyly."""
    first, further, snrs, hops = {}, {}, [], []
    for e in entries:
        hs = split_path(e["path"], e["psize"])
        hops.append(len(hs))
        if e.get("snr") is not None:
            snrs.append(e["snr"])
        for i, h in enumerate(hs):
            (first if i == 0 else further)[h] = True
    nm = lambda h: (resolve_hash(h) or ["?"])[0]
    return {"hash8": next((e.get("hash8") for e in entries if e.get("hash8")), None), "echoes": len(entries),
            "first_hop": [{"hash": h, "name": nm(h)} for h in first],
            "further": [{"hash": h, "name": nm(h)} for h in further if h not in first],
            "best_snr": max(snrs) if snrs else None, "min_hops": min(hops) if hops else None}


async def track_chan(d, mid, name, text, t0, window=35):
    """Po wyslaniu wiadomosci na kanal liczy echa od repeaterow (z dziennika odbioru obu companionow)."""
    await set_status(mid, "sent")
    target = f"{name}: {text}"
    pkt = None
    info = None
    while now() < t0 + window:
        await asyncio.sleep(2.5)
        pool = [e for dv in devices.values() for e in dv.rx_recent if e["ts"] >= t0 - 1]
        if pkt is None:
            for e in pool:
                if e["ptype"] == 5 and target in e["blob"]:
                    pkt = e["pkt_hash"]
                    break
        if pkt is not None:
            ech = [e for e in pool if e["pkt_hash"] == pkt]
            info = summarize_echoes(ech)
            await set_status(mid, "heard", info)
    if pkt is None:
        await set_status(mid, "noecho")
    else:
        await set_status(mid, "heard", info)


DM_MAX_ATTEMPTS = 5
DM_FLOOD_AFTER = 2  # po tylu nieudanych probach kasujemy trase i idziemy flood


def outgoing_packet_info(entries, hd, t0, t1):
    """Wyslana wiadomosc prywatna w dzienniku odbioru radi programu (jedno radio slyszy nadawanie drugiego, repeatery powtarzaja).
    Rozpoznanie: typ TEXT_MSG, pierwsze dwa bajty ladunku (skrot odbiorcy, skrot nadawcy) i okno czasu danej proby.
    Trafienie musi byc jednoznaczne (jeden hash pakietu), inaczej None. Trasa bezposrednia: sciezka pierwszej slyszanej kopii;
    flood: repeatery, ktore powtorzyly jako pierwsze."""
    cands = [e for e in entries if hd and e.get("hd") == hd and e.get("hash8") and t0 <= e["ts"] <= t1]
    if len({e["hash8"] for e in cands}) != 1:
        return None
    first = min(cands, key=lambda e: e["ts"])
    nm = lambda h: (resolve_hash(h) or ["?"])[0]
    out = {"hash8": first["hash8"]}
    if str(first.get("route") or "").upper() in ("DIRECT", "TC_DIRECT"):
        out["kind"] = "direct"
        out["route"] = [{"hash": h, "name": nm(h)} for h in split_path(first["path"], first["psize"])]
    else:
        out["kind"] = "flood"
        heads = []
        for e in sorted(cands, key=lambda e: e["ts"]):
            hs = split_path(e["path"], e["psize"])
            if hs and hs[0] not in heads:
                heads.append(hs[0])
        out["route"] = [{"hash": h, "name": nm(h)} for h in heads]
    return out


def ack_packet_info(rx_recent, code, hdp=None, t0=None, t1=None):
    """Pakiet ACK o danym kodzie z dziennika odbioru radia (dopasowanie dokladne po 4 bajtach kodu).
    ACK idzie tez wieloma sciezkami i slychac kopie posrednie, wiec bierzemy pierwsza odebrana: to ta, ktora radio dostarczylo.
    Dla trasy flood sciezka w naglowku to repeatery, ktorymi ACK przeszedl od odbiorcy do nas; dla trasy bezposredniej
    naglowek niesie tylko pozostale przeskoki, wiec listy repeaterow nie podajemy."""
    code = str(code or "").lower()
    cands = [e for e in rx_recent if e.get("pl") and e["pl"].lower() == code and e.get("hash8")]
    via_path = False
    if code and not cands and hdp and t0 is not None:
        # ACK wraca tez w pakiecie PATH (szyfrowany): kodu nie odczytamy, ale widac adresata i nadawce (pierwsze dwa bajty ladunku:
        # skrot nas, skrot odbiorcy wiadomosci), wiec bierzemy ostatni taki pakiet PATH tuz przed ACK
        cands = [e for e in rx_recent if e.get("hdp") == hdp and e.get("hash8") and t0 <= e["ts"] <= (t1 if t1 is not None else e["ts"])]
        via_path = bool(cands)
    if not code or not cands:
        return None
    first = max(cands, key=lambda e: e["ts"]) if via_path else min(cands, key=lambda e: e["ts"])
    out = {"hash8": first["hash8"], "ack": True}
    if via_path:
        out["ack_in_path"] = True
    if str(first.get("route") or "").upper() in ("FLOOD", "TC_FLOOD"):
        nm = lambda h: (resolve_hash(h) or ["?"])[0]
        out["route"] = [{"hash": h, "name": nm(h)} for h in split_path(first["path"], first["psize"])]
    return out


async def send_dm_attempts(d, c, text, mid, ts):
    """Do 5 prob doreczenia wiadomosci prywatnej; konczy sie przy pierwszym ACK."""
    codes = set()
    got = asyncio.Event()
    acked = []

    async def on_ack(ev):
        code = (ev.payload or {}).get("code")
        if code and str(code) in codes:
            acked.append(str(code))
            got.set()
    sub = d.mc.subscribe(EventType.ACK, on_ack)
    t0 = t_att = now()
    me = str((getattr(d.mc, "self_info", None) or {}).get("public_key", ""))[:2].lower()
    dst = str(c.get("public_key", ""))[:2].lower()
    hdp = me + dst if len(me) == 2 and len(dst) == 2 else None  # PATH od odbiorcy do nas: skrot adresata (my), skrot nadawcy (odbiorca)
    hd = dst + me if len(me) == 2 and len(dst) == 2 else None  # pierwsze 2 bajty ladunku TEXT_MSG: skrot odbiorcy, skrot nadawcy

    def msg_info():
        """Link i trasa samej wyslanej wiadomosci (tej proby), jesli radia programu ja uslyszaly jednoznacznie."""
        try:
            allrx = [e for dv in devices.values() for e in dv.rx_recent]
            m = outgoing_packet_info(allrx, hd, t_att - 1, now() + 1)
            return {"msg": m} if m else {}
        except Exception:
            return {}
    try:
        for attempt in range(DM_MAX_ATTEMPTS):
            if attempt == DM_FLOOD_AFTER:
                async with d.lock:
                    await d.mc.commands.reset_path(c)
            await set_status(mid, "sent", {"attempt": attempt + 1, "max": DM_MAX_ATTEMPTS,
                                           "flood": attempt >= DM_FLOOD_AFTER})
            t_att = now()
            async with d.lock:
                r = await d.mc.commands.send_msg(c, text, timestamp=ts, attempt=attempt)
            if not ok_event(r):
                await set_status(mid, "noack", {"err": str(r.type), "attempt": attempt + 1, "max": DM_MAX_ATTEMPTS})
                return
            exp = (r.payload or {}).get("expected_ack")
            codes.add(exp.hex() if isinstance(exp, (bytes, bytearray)) else str(exp))
            wait = max(float((r.payload or {}).get("suggested_timeout", 4000)) / 800.0, 8.0)
            try:
                await asyncio.wait_for(got.wait(), timeout=wait)
            except asyncio.TimeoutError:
                continue
            info = {"rtt_ms": int((now() - t0) * 1000), "attempt": attempt + 1, "max": DM_MAX_ATTEMPTS}
            try:
                for _ in range(8):  # wpis w dzienniku odbioru zwykle jest juz na miejscu; chwila zapasu na kolejnosc zdarzen
                    extra = ack_packet_info(d.rx_recent, acked[-1] if acked else "", hdp, t0 - 1, now() + 1)
                    if extra:
                        info.update(extra)
                        break
                    await asyncio.sleep(0.25)
            except Exception:
                pass
            info.update(msg_info())
            await set_status(mid, "ack", info)
            return
        await set_status(mid, "noack", {"attempt": DM_MAX_ATTEMPTS, "max": DM_MAX_ATTEMPTS, **msg_info()})
    except Exception as e:
        await set_status(mid, "noack", {"err": str(e)})
    finally:
        try:
            d.mc.unsubscribe(sub)
        except Exception:
            pass


# ---------------------------------------------------------------- urzadzenie
LINK_PING_S = 8      # limit na odpowiedz radia przy pomiarze lacza
LINK_KEEP = 10       # ile ostatnich pomiarow bierzemy do oceny
LINK_DROP_S = 1800   # ocene obnizaja tylko zerwania z ostatnich 30 minut: wskaznik ma pokazywac obecny stan, nie historie


SLEEP_GAP_S = 30     # taka przerwa miedzy tyknieciami zegara programu oznacza, ze komputer spal
WAKE_GRACE_S = 120   # tyle po wybudzeniu zerwania i nieudane pomiary sa normalne i nie obnizaja oceny lacza
WAKE = {"tick": time.time(), "at": 0.0}


def check_wake():
    """Wykrywa uspienie komputera po przeskoku zegara. Zwraca True przez WAKE_GRACE_S po wybudzeniu; zerwania z momentu
    usypiania i pomiary sprzed przerwy przestaja sie liczyc."""
    t = now()
    last, WAKE["tick"] = WAKE["tick"], t
    if t - last > SLEEP_GAP_S:
        WAKE["at"] = t
        for d in devices.values():
            d.drops = [x for x in d.drops if x < last - 15]
            d.rtts = []
        print(f"wybudzenie po uspieniu ({int(t - last)} s): zerwania z tym zwiazane nie sa liczone", flush=True)
    return t - WAKE["at"] < WAKE_GRACE_S


async def wake_watch():
    while True:
        check_wake()
        await asyncio.sleep(5)


def link_grade(avg_ms, fails, drops, cps):
    """Ocena lacza BLE: 'good' / 'medium' / 'bad' (albo None, gdy brak pomiarow). Wchodza: srednie opoznienie, nieudane pomiary
    z ostatnich LINK_KEEP, rozlaczenia z ostatnich LINK_DROP_S i szybkosc ostatniego wczytania kontaktow (kontaktow na sekunde)."""
    if avg_ms is None and not fails:
        return None
    g = 0
    if avg_ms is not None:
        g = 2 if avg_ms >= 1500 else 1 if avg_ms >= 500 else 0
    g = max(g, 2 if fails >= 3 else 1 if fails >= 1 else 0, 2 if drops >= 3 else 1 if drops >= 1 else 0, 1 if (cps is not None and cps < 1.5) else 0)
    return ("good", "medium", "bad")[g]


BLE_CONNECT_S = 40  # limit na samo polaczenie Bluetooth
CONTACTS_IDLE_S = 15   # tyle sekund bez NOWEGO kontaktu uznajemy odczyt za urwany (to limit bezczynnosci, nie calego odczytu)
CONTACTS_DONE_S = 4    # wszystkie zapowiedziane kontakty sa, a koncowego komunikatu radia nie ma tyle sekund: odczyt uznajemy za kompletny
SLOW_PAUSE_S = 0.08     # wolny odczyt: przerwa miedzy pojedynczymi zapytaniami o kontakt (adapter dostaje chwile na odebranie)
SLOW_MAX_TRY = 600      # wolny odczyt: najwyzej tyle pojedynczych zapytan w jednym przejsciu
SLOW_GATE = asyncio.Lock()  # wolny odczyt: tylko jedno radio naraz (jeden adapter Bluetooth, jedno lacze)
CONTACTS_RETRY = (2, 5)  # przerwy przed kolejnymi ponowieniami niepelnego odczytu (ostatnia powtarza sie)
RETRY_S = 20        # przerwa po nieudanej probie


class Device:
    def __init__(self, cfg):
        self.id = cfg["id"]
        self.name = cfg["name"]
        self.addr = cfg["address"]
        self.enabled = cfg.get("enabled", True)
        self.slow = bool(cfg.get("slow_read", False))  # wolny odczyt kontaktow (slabe adaptery Bluetooth)
        self.bot_only = bool(cfg.get("bot_only", False))  # radio tylko dla bota: bez kontaktow, bez wlasnego nadawania
        self.mc = None
        self.status = "idle" if self.enabled else "disabled"
        self.err = ""
        self.lock = asyncio.Lock()
        self.switch_lock = asyncio.Lock()  # wylacz / wlacz / polacz od nowa: po jednym, zeby nie powstalo dwoch nadzorcow
        self.last_stats = {}
        self.chan_names = []
        self.max_contacts = 350
        self.max_channels = 8
        self.profile = cfg.get("profile")  # ostatnio odczytana konfiguracja radia (pokazywana tez, gdy jest rozlaczone)
        self.pubkey = str(cfg.get("pubkey") or "")  # ostatnio znany klucz radia (potrzebny tez, gdy jest rozlaczone)
        self.chan_names = list((self.profile or {}).get("channels_idx") or [])  # ostatnio znana lista kanalow do czasu swiezego odczytu
        self.chan_ids = list(cfg.get("chan_ids") or [])  # identyfikatory kanalow w tych samych miejscach
        self.last_sync = 0.0
        self.recent_chan = []
        self.rx_recent = []
        self.task = None
        self.expected_gone = set()       # kontakty usuniete swiadomie (przez nas); nie zglaszamy ich jako "zniknely"
        self.expected_chan_gone = set()
        self.last_full_event = 0.0
        self.sync_ok = False             # czy ostatni odczyt kontaktow i kanalow z radia byl kompletny
        self.stage = ""                  # etap laczenia (ble, contacts, channels, finish)
        self.since = 0.0                 # kiedy zaczela sie biezaca proba polaczenia
        self.retry_at = 0.0              # kiedy nastepna proba po bledzie
        self.wake = None                 # przerwanie oczekiwania na ponowienie
        self.cont = {"loaded": 0, "of": 0, "complete": True, "retry_at": 0.0}  # odczyt kontaktow w tle: postep i ponawianie
        self.cont_task = None
        self.chans_ok = False
        self.rtts = []                   # ostatnie pomiary opoznienia (ms; None = brak odpowiedzi)
        self.cps = None                  # kontaktow na sekunde przy ostatnim pelnym wczytaniu
        self.expect_disc = False         # rozlaczenie na nasze polecenie nie jest "zerwaniem lacza"
        self.drop_marked = False
        self.drops = []  # liczymy od uruchomienia programu (historia zostaje w dzienniku zdarzen radia)

    def me(self):
        si = getattr(self.mc, "self_info", None) or {}
        return str(si.get("public_key") or self.pubkey or "")[:12].lower() or None

    def remember_identity(self):
        pk = str((getattr(self.mc, "self_info", None) or {}).get("public_key") or "").lower()
        if not pk:
            return
        if pk != self.pubkey:
            self.pubkey = pk
            entry = next((x for x in CFG["devices"] if x["id"] == self.id), None)
            if entry is not None:
                entry["pubkey"] = pk
                save_config()
        claim_messages(self.id, pk[:12])

    def connected(self):
        try:
            return self.mc is not None and self.mc.is_connected
        except Exception:
            return False

    async def push_status(self):
        await broadcast({"type": "device", "device": self.info()})

    def info(self):
        si = dict(self.mc.self_info) if self.mc and getattr(self.mc, "self_info", None) else {}
        return {
            "id": self.id, "name": self.name, "address": self.addr, "enabled": self.enabled, "slow_read": self.slow, "bot_only": self.bot_only,
            # "connected" dopiero po wczytaniu kontaktow; wczesniej zostaje "connecting"
            "status": "connected" if self.connected() and self.status != "connecting" else self.status, "err": self.err,
            "node_name": si.get("name"), "pubkey": (si.get("public_key") or "")[:16],
            "pubkey_full": si.get("public_key") or "",
            "me": self.me(),
            "contacts": {"loaded": self.cont["loaded"], "of": self.cont["of"], "complete": self.cont["complete"],
                         "retry_in": max(0, int(self.cont["retry_at"] - now())) if self.cont["retry_at"] else None, "err": self.cont.get("err"),
                         "stall": (self.cont.get("diag") or {}).get("n")},
            "link": self.link_info(),
            "stage": self.stage, "elapsed": int(now() - self.since) if self.since and self.status == "connecting" else None,
            "retry_in": max(0, int(self.retry_at - now())) if self.retry_at and self.status == "error" else None,
            "radio": [si.get("radio_freq"), si.get("radio_bw"), si.get("radio_sf"), si.get("radio_cr")],
            "tx": si.get("tx_power"), "lat": si.get("adv_lat"), "lon": si.get("adv_lon"),
            "stats": self.last_stats,
            "channels": self.chan_names,
            "chan_ids": self.chan_ids,
            "profile": self.profile,
        }

    async def set_stage(self, stage):
        self.stage = stage
        await self.push_status()

    def record_drop(self):
        """Lacze Bluetooth pekło samo (nie na nasze polecenie): zapamietujemy, zeby pokazac, jak stabilne jest to radio."""
        if self.drop_marked or self.expect_disc:
            return
        self.drop_marked = True
        if check_wake():  # rozlaczenie przy wybudzaniu komputera to nie jest wada lacza
            return
        self.drops.append(now())
        try:
            radio_event(self.id, "ble_drop", {"stage": self.stage or "", "uptime_s": int(now() - self.since) if self.since else None})
        except Exception:
            pass

    def link_info(self):
        ok = [r for r in self.rtts if r is not None]
        avg = sum(ok) / len(ok) if ok else None
        fails = sum(1 for r in self.rtts if r is None)
        drops24 = sum(1 for t in self.drops if now() - t < 86400)
        recent = sum(1 for t in self.drops if now() - t < LINK_DROP_S)
        return {"grade": link_grade(avg, fails, recent, self.cps), "rtt_ms": int(self.rtts[-1]) if self.rtts and self.rtts[-1] is not None else None,
                "rtt_avg": int(avg) if avg is not None else None, "fails": fails, "n": len(self.rtts), "drops24": drops24, "drops30": recent,
                "cps": round(self.cps, 1) if self.cps else None}

    async def link_ping(self):
        """Pomiar lacza: czas odpowiedzi na najtansze polecenie (bateria). Mierzymy po zdobyciu blokady, wiec czekanie na inne
        operacje nie psuje wyniku."""
        if not self.connected() or self.status != "connected" or not self.cont.get("complete", True) or SLOW_GATE.locked():
            return
        rtt = None
        try:
            async with self.lock:
                t0 = time.perf_counter()
                r = await asyncio.wait_for(self.mc.commands.get_bat(), LINK_PING_S)
                if r is not None and r.type != EventType.ERROR:
                    rtt = (time.perf_counter() - t0) * 1000
        except Exception:
            rtt = None
        if check_wake() and rtt is None:
            return
        self.rtts = (self.rtts + [rtt])[-LINK_KEEP:]
        await self.push_status()

    async def connect(self):
        self.status = "connecting"
        self.err = ""
        self.expect_disc = False
        self.drop_marked = False
        self.since, self.retry_at = now(), 0.0
        await self.set_stage("ble")
        if not str(self.addr or "").strip():  # pusty adres lacz z pierwszym lepszym radiem w okolicy: nigdy
            raise ConnectionError(tr("brak adresu Bluetooth; usuń to urządzenie i dodaj je przez skanowanie"))
        try:
            mc = await asyncio.wait_for(MeshCore.create_ble(self.addr), BLE_CONNECT_S)
        except asyncio.TimeoutError:
            raise ConnectionError(tr("radio nie odpowiada od {s} s: sprawdź zasilanie, zasięg Bluetooth i czy telefon nie jest z nim połączony", s=BLE_CONNECT_S))
        if mc is None:
            raise ConnectionError(tr("nie można połączyć: sparuj urządzenie z komputerem (PIN) i rozłącz je w telefonie"))
        self.mc = mc
        self.remember_identity()
        mc.subscribe(EventType.CHANNEL_MSG_RECV, self.on_chan)
        mc.subscribe(EventType.CONTACT_MSG_RECV, self.on_dm)
        mc.subscribe(EventType.ADVERTISEMENT, self.on_adv)
        mc.subscribe(EventType.NEW_CONTACT, self.on_adv)
        mc.subscribe(EventType.RX_LOG_DATA, self.on_rxlog)
        mc.subscribe(EventType.DISCONNECTED, self.on_disc)
        mc.subscribe(EventType.CONTACT_DELETED, self.on_contact_deleted)  # radio samo usunelo kontakt (np. nadpisanie najstarszego)
        mc.subscribe(EventType.CONTACTS_FULL, self.on_contacts_full)
        await mc.start_auto_message_fetching()
        # przy kazdym podlaczeniu czytamy z radia wszystko, co ono trzyma: limity, kontakty, kanaly (nie polegamy na starej pamieci)
        try:
            di = (await mc.commands.send_device_query()).payload or {}
            self.max_contacts = int(di.get("max_contacts") or self.max_contacts)
            self.max_channels = int(di.get("max_channels") or self.max_channels)
        except Exception:
            pass
        chans_ok = False
        self.cont = {"loaded": 0, "of": self.max_contacts, "complete": False, "retry_at": 0.0}
        if self.bot_only:  # radio bota nie potrzebuje kontaktow: polaczenie jest szybsze i stabilniejsze
            self.cont = {"loaded": 0, "of": 0, "complete": True, "retry_at": 0.0}
        await self.set_stage("channels")
        try:
            mc.set_decrypt_channel_logs(True)  # biblioteka potrzebuje kluczy kanalow, zeby odszyfrowac dziennik
            chans = await read_channels(mc, self.max_channels)
            if any(c.get("unreliable") for c in chans) or (self.chan_names and not any(c["name"] for c in chans)):
                await asyncio.sleep(2)  # podejrzany odczyt (slabe lacze BLE): jedna powtorka zamiast zapamietywania pustej listy
                chans = await read_channels(mc, self.max_channels)
            chans_ok = not any(c.get("unreliable") for c in chans)
            remember_channels(self, chans)
            new = [] if self.bot_only else [c["name"] for c in chans if channel_upsert(c["secret"], c["name"])]  # kanaly, ktorych program jeszcze nie znal (radio bota niczego nie importuje)
            db.commit()
            if new:
                await broadcast({"type": "channels_imported", "device": self.id, "names": new})
            if chans_ok and not self.bot_only:
                claim_channel_messages(self.id, self.chan_ids)
                await sync_channels(self, chans)
        except Exception:
            pass
        await self.set_stage("finish")
        try:
            await mc.commands.set_time(int(time.time()))
        except Exception:
            pass
        self.chans_ok = chans_ok
        self.sync_ok = False
        self.connected_at = now()
        self.status = "connected"  # radio jest uzywalne bez czekania na kontakty (kilkaset kontaktow przez Bluetooth potrafi trwac minuty)
        self.stage = ""
        await self.push_status()
        if self.cont_task:
            self.cont_task.cancel()
            self.cont_task = None
        if not self.bot_only:
            self.cont_task = asyncio.create_task(self.contacts_loop())

    async def contacts_loop(self):
        """Pelny odczyt tabeli kontaktow w tle, z postepem. Gdy sie urwie, ponawia (po 2 s, potem co 5 s) i niczego nie usuwa z pamieci
        programu na podstawie niepelnej listy (sync_contacts tnie tylko po kompletnym odczycie)."""
        t_start = time.perf_counter()

        async def progress():
            while True:
                await asyncio.sleep(1.5)
                try:
                    reader = getattr(self.mc, "_reader", None)
                    self.cont.update(loaded=len(self.mc.contacts), of=int(getattr(reader, "contact_nb", 0) or self.cont.get("of") or self.max_contacts))
                    await self.push_status()
                except Exception:
                    pass
        attempt = 0
        while self.connected():
            self.cont.update(complete=False, retry_at=0.0)
            prog = asyncio.create_task(progress())
            ok = False
            t_try = time.monotonic()
            diag = None
            try:
                res = await sync_contacts(self)
                ok = bool(res.get("complete"))
                if not ok:
                    exp = int(getattr(getattr(self.mc, '_reader', None), 'contact_nb', 0) or 0)
                    diag = contact_diag(self, "radio zakonczylo wysylanie z mniejsza liczba kontaktow, niz zapowiedzialo", exp, time.monotonic() - t_try)
                    msg = f"niepelny odczyt: {res.get('in_radio')} kontaktow, radio zapowiadalo {exp}"
                    if msg != self.cont.get("err") or attempt % 10 == 0:
                        print(f"[{self.name}] {msg} (proba {attempt + 1})", flush=True)
                    self.cont["err"] = msg
            except asyncio.CancelledError:
                prog.cancel()
                raise
            except Exception as e:
                ok = False
                exp = int(getattr(getattr(self.mc, '_reader', None), 'contact_nb', 0) or 0)
                diag = contact_diag(self, "odczyt urwal sie (brak nowych kontaktow, blad albo limit czasu)", exp, time.monotonic() - t_try)
                msg = f"{type(e).__name__}: {e}"[:160]
                if msg != self.cont.get("err") or attempt % 10 == 0:  # przy uporczywym bledzie nie zalewamy konsoli
                    print(f"[{self.name}] odczyt kontaktow nieudany (proba {attempt + 1}): {msg}", flush=True)
                self.cont["err"] = msg
                if not isinstance(e, ValueError):
                    traceback.print_exc()
            finally:
                prog.cancel()
            if ok:
                self.cont.pop("err", None)
                self.cont.pop("diag", None)
                break
            if diag:
                self.cont["diag"] = diag
                if attempt in (0, 2, 9) or attempt % 20 == 0:  # pelny opis w konsoli i w dzienniku zdarzen, bez zalewania
                    print(f"[{self.name}] diagnostyka odczytu kontaktow (proba {attempt + 1}): {diag['how']}; dotarlo {diag['n']} z {diag['expected']} "
                          f"(~{diag['kb']} kB) po {diag['secs']} s; ostatnie: {', '.join(diag['last'])}; lastmod=0: {diag['lastmod0']}, lastmod sprzed synchronizacji zegara: {diag['lastmod_small']}; "
                          f"brakuje wzgledem ostatniej pelnej migawki: {diag['missing']} {diag['missing_names']}", flush=True)
                    try:
                        radio_event(self.id, "contacts_read_failed", dict(diag, attempt=attempt + 1))
                    except Exception:
                        pass
            wait = CONTACTS_RETRY[min(attempt, len(CONTACTS_RETRY) - 1)]
            attempt += 1
            self.cont.update(loaded=len(self.mc.contacts) if self.mc else 0, retry_at=now() + wait)
            await self.push_status()
            await asyncio.sleep(wait)
        if not self.connected():
            return
        self.cont.update(loaded=len(self.mc.contacts), of=len(self.mc.contacts), complete=True, retry_at=0.0)
        self.cps = len(self.mc.contacts) / max(time.perf_counter() - t_start, 0.5)
        self.sync_ok = self.chans_ok
        try:
            await self.snapshot()
        except Exception:
            pass
        await self.push_status()
        asyncio.create_task(read_profile(self))  # pelna konfiguracja radia w tle (kilka sekund)

    async def on_disc(self, ev):
        if self.status == "connected":
            self.record_drop()
        self.status = "disconnected"
        await self.push_status()

    async def on_contact_deleted(self, ev):
        pk = str((ev.payload or {}).get("pubkey", "")).lower()
        name = ((self.mc.contacts.get(pk) or {}).get("adv_name") if self.mc else None) or node_name_for(pk)
        self.expected_gone.add(pk[:12])  # to zdarzenie jest juz opisane; porownanie stanu go nie powtorzy
        await broadcast({"type": "radio_event", "event": radio_event(self.id, "radio_deleted", {"name": name, "key": pk[:12]})})

    async def on_contacts_full(self, ev):
        if now() - self.last_full_event < 600:
            return
        self.last_full_event = now()
        await broadcast({"type": "radio_event", "event": radio_event(self.id, "contacts_full", {"contacts": len(self.mc.contacts), "max": self.max_contacts})})

    def radio_prefs(self):
        si = getattr(self.mc, "self_info", None) or {}
        return {"name": si.get("name"), "lat": round(float(si.get("adv_lat") or 0), 5), "lon": round(float(si.get("adv_lon") or 0), 5),
                "radio": [si.get("radio_freq"), si.get("radio_bw"), si.get("radio_sf"), si.get("radio_cr")], "tx": si.get("tx_power"),
                "favs": sorted(k[:12] for k, c in self.mc.contacts.items() if (c.get("flags") or 0) & 1)}

    async def snapshot(self, record_only=False):
        """Zapamietuje stan radia (kontakty, kanaly, ustawienia, ulubione, czas pracy) i porownuje z poprzednim: zniknieci kontakty,
        kanaly i ulubione, zmiana ustawien poza programem oraz restart radia trafiaja do zdarzen. Porownanie robimy tylko po
        kompletnym odczycie (zerwane BLE dawaloby falszywe zniknięcia); record_only zapisuje stan po zmianie zrobionej w programie."""
        uptime = None
        try:
            async with self.lock:
                r = await self.mc.commands.get_stats_core()
            if r is not None and r.type == EventType.STATS_CORE:
                uptime = (r.payload or {}).get("uptime_secs")
        except Exception:
            pass
        keys = sorted(k[:12] for k in self.mc.contacts)
        chans = [n for n in self.chan_names if n]
        prefs = self.radio_prefs()
        evs = []
        last = db.execute("select uptime, keys, names, prefs from radio_state where device=? order by ts desc limit 1", (self.id,)).fetchone()
        if last and self.sync_ok and not record_only:
            p_up, p_keys, p_names, p_prefs = last
            if uptime is not None and p_up is not None and uptime < p_up:
                evs.append(("restarted", {"uptime": uptime, "previous": p_up}))
            try:
                before = set(json.loads(p_keys or "[]"))
                names_before = json.loads(p_names or "[]")
                old = json.loads(p_prefs or "{}")
            except ValueError:
                before, names_before, old = set(), [], {}
            gone = sorted(k for k in before if k not in set(keys) and k not in self.expected_gone)
            if gone:
                fav_gone = [k for k in gone if k in set(old.get("favs") or [])]
                evs.append(("contacts_gone", {"count": len(gone), "before": len(before), "total": len(keys),
                                              "names": [node_name_for(k) for k in gone[:8]],
                                              "fav_names": [node_name_for(k) for k in fav_gone[:8]], "fav_count": len(fav_gone)}))
            lost = [n for n in names_before if n not in chans and n not in self.expected_chan_gone]
            if lost:
                evs.append(("channels_gone", {"names": lost, "before": len(names_before), "total": len(chans)}))
            changed = []
            if old:
                for k, label in (("name", "name"), ("radio", "radio"), ("tx", "tx")):
                    if old.get(k) is not None and old.get(k) != prefs.get(k):
                        changed.append({"field": label, "old": old.get(k), "new": prefs.get(k)})
                o_lat, o_lon, n_lat, n_lon = old.get("lat") or 0, old.get("lon") or 0, prefs["lat"], prefs["lon"]
                if (o_lat or o_lon) and (not (n_lat or n_lon) or hav(o_lat, o_lon, n_lat, n_lon)[0] > 2):  # pozycja wyzerowana albo przesunieta o ponad 2 km
                    changed.append({"field": "position", "old": [o_lat, o_lon], "new": [n_lat, n_lon]})
            if changed:
                evs.append(("settings_changed", {"changes": changed}))
            if changed and (lost or len(gone) >= 3):  # ustawienia, kanaly i kontakty naraz: tak wyglada reset pamieci radia
                evs.append(("reset_suspected", {"fields": [c["field"] for c in changed], "channels": len(lost), "contacts": len(gone)}))
        self.expected_gone.clear()
        self.expected_chan_gone.clear()
        if self.sync_ok or not last or record_only:
            db.execute("insert into radio_state(ts,device,contacts,max_contacts,channels,max_channels,uptime,keys,names,prefs) values(?,?,?,?,?,?,?,?,?,?)",
                       (now(), self.id, len(keys), self.max_contacts, len(chans), self.max_channels, uptime,
                        json.dumps(keys), json.dumps(chans, ensure_ascii=False), json.dumps(prefs, ensure_ascii=False)))
            db.execute("delete from radio_state where device=? and ts not in (select ts from radio_state where device=? order by ts desc limit ?)",
                       (self.id, self.id, STATE_KEEP))
            db.commit()
        for kind, data in evs:
            await broadcast({"type": "radio_event", "event": radio_event(self.id, kind, data)})

    async def disconnect(self):
        if self.status == "connected" and not self.connected():
            self.record_drop()  # nadzorca zauwazyl zerwanie przed nami
        self.expect_disc = True
        if self.cont_task and self.cont_task is not asyncio.current_task():
            self.cont_task.cancel()
            self.cont_task = None
        self.cont = {"loaded": 0, "of": 0, "complete": True, "retry_at": 0.0}
        try:
            if self.mc:
                await self.mc.disconnect()
        except Exception:
            pass
        self.mc = None

    async def supervisor(self):
        while True:
            try:
                if not self.enabled:
                    await asyncio.sleep(3)
                    continue
                if not self.connected():
                    await self.disconnect()  # po zerwaniu zamknij stary klient BLE, inaczej Windows trzyma uchwyt
                    try:
                        await asyncio.wait_for(self.connect(), 240)  # zawieszona proba laczenia nie moze blokowac na zawsze
                    except asyncio.TimeoutError:
                        raise TimeoutError("laczenie z radiem trwalo zbyt dlugo (przerwano, ponawiam)")
                await asyncio.sleep(5)
            except asyncio.CancelledError:
                raise
            except Exception as e:
                self.status = "error"
                self.stage = ""
                self.err = (str(e) if isinstance(e, ConnectionError) and str(e) else f"{type(e).__name__}: {e}")[:200]
                self.retry_at = now() + RETRY_S
                try:
                    await self.push_status()
                except Exception:
                    pass
                await self.disconnect()
                await asyncio.sleep(RETRY_S)

    async def on_chan(self, ev):
        p = ev.payload
        if self.bot_only:  # radio bota: tylko swieze wiadomosci z eteru; zalegle z kolejki radia (po polaczeniu) pomijamy
            try:
                if abs(time.time() - int(p.get("sender_timestamp"))) > BOT_FRESH_S:
                    return
            except (TypeError, ValueError):
                return
        text = str(p.get("text", ""))
        sender, body = split_sender(text)
        self.recent_chan.append((now(), p.get("channel_idx"), text))
        self.recent_chan = self.recent_chan[-300:]
        # wspolny klucz: nasza wlasna wiadomosc slyszana przez drugie urzadzenie nie jest nowa wiadomoscia
        own = {dv.mc.self_info.get("name") for dv in devices.values() if dv.mc and getattr(dv.mc, "self_info", None)}
        if sender and sender in own:
            body_text = body
            ck = channel_key_of(self.id, p.get("channel_idx"))
            row = db.execute("select id, devices from messages where kind='chan' and " + ("chan_key=?" if ck else "chan=?") +
                             " and direction='out' and text=? and ts>? order by ts desc limit 1",
                             (ck or p.get("channel_idx"), body_text, now() - 180)).fetchone()
            if row:
                devs = set(filter(None, (row[1] or "").split(",")))
                devs.add(self.id)
                db.execute("update messages set devices=? where id=?", (",".join(sorted(devs)), row[0]))
                db.commit()
                await broadcast({"type": "msg_heard_by", "id": row[0], "device": self.id,
                                 "hops": p.get("path_len"), "snr": p.get("SNR")})
                bc = bot_cfg()
                if bc["enabled"] and bc.get("answer_own") and bc.get("device") == self.id and sender != (self.mc.self_info or {}).get("name"):
                    rx_seen(row[0], self.id, p.get("path_len"), p.get("SNR"))  # inne nasze radio (np. Lily) napisalo do bota: radio bota to uslyszalo
                    asyncio.create_task(bot_on_message({"id": row[0], "kind": "chan", "chan": p.get("channel_idx"), "sender": sender, "text": body_text,
                                                        "hops": p.get("path_len"), "snr": p.get("SNR"), "devices": self.id, "chan_key": ck}))
                return
            await store_message(self.id, "chan", p.get("channel_idx"), "", sender, body_text,
                                p.get("path_len"), p.get("SNR"), "out", p.get("sender_timestamp"))
            return
        await store_message(self.id, "chan", p.get("channel_idx"), "", sender, body if sender else text,
                            p.get("path_len"), p.get("SNR"), "in", p.get("sender_timestamp"))

    def dm_packet_info(self, p):
        """Hash pakietu i trasa przychodzacej wiadomosci prywatnej, z wpisu w dzienniku odbioru (RX log) tego radia.
        Dopasowanie po typie (TXT_MSG), czasie, SNR i liczbie hopow; gdy nie ma jednego pewnego trafienia, zwraca None
        (wolimy nic nie pokazac niz zgadywac)."""
        try:
            hops, snr, t = p.get("path_len"), p.get("SNR"), now()
            direct = hops is not None and int(hops) == 255  # 255: wiadomosc dotarla zapisana trasa bezposrednia (sciezka zuzyta po drodze)
            if hops is None or not (direct or 0 <= int(hops) < 64):
                return None
            cands = []
            for e in self.rx_recent:
                if t - e["ts"] > 120 or e.get("ptype") is None or int(e["ptype"]) != 2 or not e.get("hash8"):
                    continue
                if direct:
                    if str(e.get("route") or "").upper() not in ("DIRECT", "TC_DIRECT"):
                        continue
                elif len(split_path(e["path"], e["psize"])) != int(hops):
                    continue
                if snr is not None and e.get("snr") is not None and abs(float(e["snr"]) - float(snr)) > 0.5:
                    continue
                cands.append(e)
            if len({e["hash8"] for e in cands}) != 1:
                return None
            first = min(cands, key=lambda e: e["ts"])  # ta sama wiadomosc moze dojsc kilkoma trasami; radio oddaje pierwsza kopie
            if direct:  # po drodze sciezka jest zuzywana, wiec repeaterow nie znamy; hash pakietu i link zostaja
                return {"hash8": first["hash8"], "direct": True, "route": []}
            nm = lambda h: (resolve_hash(h) or ["?"])[0]
            return {"hash8": first["hash8"],
                    "route": [{"hash": h, "name": nm(h)} for h in split_path(first["path"], first["psize"])]}
        except Exception:
            return None

    async def on_dm(self, ev):
        p = ev.payload
        if self.bot_only:  # radio bota nie prowadzi rozmow prywatnych: nie wczytujemy ich z radia
            return
        if p.get("txt_type") == 1:  # odpowiedz CLI repeatera: odbiera ja rpt_cmd, to nie jest wiadomosc prywatna
            return
        pre = str(p.get("pubkey_prefix", ""))
        name = pre
        try:
            c = self.mc.get_contact_by_key_prefix(pre)
            if c:
                name = c.get("adv_name", pre)
        except Exception:
            pass
        msg = await store_message(self.id, "dm", None, pre, name, str(p.get("text", "")),
                                  p.get("path_len"), p.get("SNR"), "in", p.get("sender_timestamp"), info=self.dm_packet_info(p))
        if msg and not msg.get("info"):  # wpis w dzienniku odbioru moze dojsc chwile po wiadomosci: ponawiamy dopasowanie
            asyncio.create_task(self.late_dm_info(msg["id"], p))

    async def late_dm_info(self, mid, p, tries=8, pause=1.0):
        for _ in range(tries):
            await asyncio.sleep(pause)
            info = self.dm_packet_info(p)
            if info:
                db.execute("update messages set info=? where id=? and info is null", (json.dumps(info, ensure_ascii=False), mid))
                db.commit()
                await broadcast({"type": "msg_info", "id": mid, "info": info})
                return

    async def on_adv(self, ev):
        p = ev.payload or {}
        if self.bot_only:  # kontakty i anonse z tabeli radia bota nie trafiaja do programu
            return
        if ev.type == EventType.NEW_CONTACT and p.get("public_key"):  # radio dodalo wezel do tabeli
            node_upsert(p["public_key"], p.get("adv_name"), p.get("type"), p.get("adv_lat"), p.get("adv_lon"), p.get("last_advert"), p.get("flags"))
        await broadcast({"type": "advert", "device": self.id, "data": {
            k: v for k, v in (ev.payload or {}).items() if k in ("adv_name", "public_key", "type", "adv_lat", "adv_lon")}})

    async def on_rxlog(self, ev):
        p = ev.payload or {}
        if p.get("payload_typename") == "ADVERT" and p.get("adv_key") and p.get("pkt_payload"):
            ADV_STATS["seen"] += 1
            if verify_advert(p["pkt_payload"]):  # tylko anonsy z poprawnym podpisem trafiaja do bazy
                ADV_STATS["ok"] += 1
                node_upsert(p["adv_key"], p.get("adv_name"), p.get("adv_type"), p.get("adv_lat"), p.get("adv_lon"), p.get("adv_timestamp"), air=True)
            else:
                ADV_STATS["bad"] += 1
        info = {k: v for k, v in p.items() if k not in ("payload", "raw_hex", "pkt_payload")}
        h8 = packet_hash8(p)
        if h8:
            info = {"hash8": h8, **info}  # na poczatku, zeby obciecie do 600 znakow go nie zjadlo
        pl = p.get("pkt_payload")
        self.rx_recent.append({"hash8": h8,
            "ts": now(), "ptype": p.get("payload_type"), "pkt_hash": p.get("pkt_hash"),
            "route": p.get("route_typename"),
            "pl": pl.hex() if p.get("payload_type") == 3 and isinstance(pl, (bytes, bytearray)) else None,  # ACK: 4 bajty kodu
            "hdp": pl[:2].hex() if p.get("payload_type") == 8 and isinstance(pl, (bytes, bytearray)) and len(pl) >= 2 else None,
            "hd": pl[:2].hex() if p.get("payload_type") == 2 and isinstance(pl, (bytes, bytearray)) and len(pl) >= 2 else None,  # TEXT_MSG: skroty odbiorcy i nadawcy
            "path": str(p.get("path") or ""), "psize": p.get("path_hash_size") or 1, "snr": p.get("snr"),
            # blob sluzy do szukania tekstu wiadomosci (echo): bez dlugich pol hex, bo przy dluzszych wiadomosciach obciecie ucinalo tekst
            "blob": " ".join(str(v) for k, v in p.items() if isinstance(v, str) and k not in ("raw_hex", "payload", "pkt_payload", "crypted"))[:1500]})
        self.rx_recent = self.rx_recent[-400:]
        if self.bot_only:  # w pamieci zostaje (echo, trasa dla !path); do bazy, zasiegu i animacji nie trafia (zapewnia to glowne radio)
            return
        db.execute("insert into rxlog values(?,?,?,?,?)",
                   (now(), self.id, p.get("snr"), p.get("rssi"), json.dumps(info, default=str)[:600]))
        try:
            adv_ok = p.get("payload_typename") != "ADVERT" or (p.get("adv_key") and verify_advert(p["pkt_payload"]))
            src = cov_source(p, self.home(), own_identities()) if adv_ok else None
            if src:
                cov_add(self.id, src[0], now(), p.get("snr"), p.get("rssi"), src[1])
        except Exception:
            pass
        if clients:  # strona z mapa rysuje impulsy na zywo wzdluz drogi pakietu
            try:
                ch = rx_chain(p, hop_resolver(), own_identities())
                if chain_has_link(ch):
                    await broadcast({"type": "rx_path", "chain": ch, "snr": p.get("snr")})
            except Exception:
                pass
        if now() % 50 < 1:
            db.commit()

    async def sample(self):
        if not self.connected():
            return
        async with self.lock:
            out = {}
            try:
                r = await self.mc.commands.get_stats_radio()
                if r.payload and "reason" not in r.payload:
                    out.update(r.payload)
                r = await self.mc.commands.get_stats_packets()
                if r.payload and "reason" not in r.payload:
                    out.update(r.payload)
                r = await self.mc.commands.get_bat()
                if r.payload:
                    out["bat"] = r.payload.get("level")
            except Exception:
                return
        if out:
            self.last_stats = out
            db.execute("insert into samples values(?,?,?,?,?,?,?,?,?)",
                       (now(), self.id, out.get("noise_floor"), out.get("last_rssi"), out.get("last_snr"),
                        out.get("recv"), out.get("recv_errors"), out.get("sent"), out.get("bat")))
            db.commit()
            await self.push_status()

    def home(self):
        """Punkt odniesienia dla odleglosci: "home" z konfiguracji, a bez niego pozycja tego urzadzenia."""
        if CFG.get("home"):
            return CFG["home"]
        si = (self.mc.self_info if self.mc else None) or {}
        if si.get("adv_lat") or si.get("adv_lon"):
            return {"lat": si.get("adv_lat") or 0, "lon": si.get("adv_lon") or 0}
        return None

    def contacts(self):
        res = []
        h = self.home()
        for pk, c in (self.mc.contacts if self.mc else {}).items():
            lat, lon = c.get("adv_lat") or 0, c.get("adv_lon") or 0
            d = az = None
            if h and (lat or lon):
                d, az = hav(h["lat"], h["lon"], lat, lon)
            res.append({"key": pk, "name": c.get("adv_name"), "type": c.get("type"),
                        "fav": bool((c.get("flags") or 0) & 1), "last_advert": c.get("last_advert"),
                        "lat": lat, "lon": lon, "path": c.get("out_path_len"), "dist": d, "az": az})
        return res

    def contact(self, key):
        c = self.mc.contacts.get(key)
        if c is None:
            c = next((x for k, x in self.mc.contacts.items() if k.startswith(key.lower())), None)
        if c is None:
            if not self.cont.get("complete", True):  # kontakty dopiero sie wczytuja: brak moze byc chwilowy
                raise ValueError(tr("nie ma takiego kontaktu (kontakty z radia jeszcze się wczytują: {n} z {m})", n=self.cont.get("loaded", 0), m=self.cont.get("of") or "?"))
            raise ValueError(tr("nie ma takiego kontaktu"))
        return c


devices = {}


def add_device_obj(cfg):
    d = Device(cfg)
    devices[d.id] = d
    d.task = asyncio.get_event_loop().create_task(d.supervisor())
    return d


def dev_of(body, tx=False):
    """Radio z zapytania. tx=True dla operacji, ktore nadaja przez radio z inicjatywy uzytkownika: radio bota ich nie przyjmuje."""
    d = devices.get(body.get("device"))
    if d is None:
        raise ValueError(tr("nieznane urządzenie"))
    if not d.connected():
        raise ValueError(tr("{name} nie jest połączone", name=d.name))
    if tx and d.bot_only:
        raise ValueError(tr("{name} jest radiem tylko dla bota: nadaje wyłącznie odpowiedzi bota", name=d.name))
    return d


def ok_event(r):
    return r is not None and r.type in (EventType.OK, EventType.MSG_SENT)


def all_contacts():
    seen = {}
    for d in devices.values():
        if d.mc:
            for pk, c in d.mc.contacts.items():
                seen.setdefault(pk, c)
    return seen


def resolve_hash(h):
    """Skrot sciezki (hex, 1-3 bajty) -> nazwy pasujacych kontaktow."""
    h = h.lower()
    names = [c.get("adv_name") for pk, c in all_contacts().items() if pk.lower().startswith(h)]
    return names[:3]


def resolve_path(hexpath, size):
    if not hexpath:
        return []
    step = size * 2
    out = []
    for i in range(0, len(hexpath), step):
        h = hexpath[i:i + step]
        out.append({"hash": h, "names": resolve_hash(h)})
    return out


# ---------------------------------------------------------------- API: stan i urzadzenia
async def op_update_check(body):
    """Porownuje pliki programu z repozytorium na GitHub (sumy plikow); niczego nie instaluje."""
    try:
        return await updater.check(BASE, APP_VERSION)
    except updater.UpdateError as e:
        raise ValueError(str(e))


def _exit_for_update():
    db.commit()
    raise web.GracefulExit()


AUTO_UPD = {"checked": 0, "note": ""}


def update_idle():
    """Czy mozna teraz zrestartowac program: nic nie wysylalismy w ostatnich 2 minutach (wiadomosci, testy)."""
    last = db.execute("select max(ts) from messages where direction='out'").fetchone()[0] or 0
    return now() - last > 120


async def auto_update_once():
    """Windows z instalatorem: sprawdza GitHub, a gdy jest nowsza wersja, pobiera ja, instaluje i restartuje program (jak przycisk w zakladce)."""
    if not CFG.get("auto_update", True) or not updater.can_apply(BASE):
        return
    r = await updater.check(BASE, APP_VERSION)
    AUTO_UPD["checked"] = now()
    if r["status"] != "available":
        AUTO_UPD["note"] = ""
        return
    sha = r["latest"]["sha"]
    if CFG.get("auto_update_try") == sha:  # ten commit juz raz zainstalowano bez skutku: czekamy na nowszy
        AUTO_UPD["note"] = tr("automatyczna aktualizacja do {sha} nie powiodła się, czekam na nowszą wersję", sha=sha[:7])
        return
    for _ in range(60):  # nie restartujemy w trakcie wysylania; ponawiamy co 30 s, do 30 minut
        if update_idle():
            break
        await asyncio.sleep(30)
    else:
        return
    CFG["auto_update_try"] = sha
    save_config()
    await updater.apply(BASE, DATA, sha)
    AUTO_UPD["note"] = tr("instaluję {sha}", sha=sha[:7])
    loop = asyncio.get_running_loop()
    loop.call_later(1.5, _exit_for_update)
    loop.call_later(25, lambda: os._exit(0))


async def auto_update_loop():
    await asyncio.sleep(300)
    while True:
        try:
            await auto_update_once()
        except Exception as e:  # brak sieci, limit GitHub itp.: sprobujemy za godzine
            AUTO_UPD["note"] = str(e)[:160]
        await asyncio.sleep(3600)


async def op_update_auto_set(body):
    CFG["auto_update"] = bool(body.get("on"))
    save_config()
    return CFG["auto_update"]


async def op_update_apply(body):
    """Pobiera sprawdzony commit, weryfikuje go i uruchamia instalator po zakonczeniu tego procesu. Nigdy zdalnie."""
    if IS_REMOTE.get():
        raise ValueError(tr("aktualizacja jest niedostępna przy dostępie zdalnym"))
    try:
        r = await updater.apply(BASE, DATA, str(body.get("sha", "")), force=bool(body.get("force")))
    except updater.UpdateError as e:
        raise ValueError(str(e))
    loop = asyncio.get_running_loop()
    loop.call_later(1.5, _exit_for_update)  # odpowiedz zdazy dojsc do strony
    loop.call_later(25, lambda: os._exit(0))  # gdyby zamykanie sie zawiesilo (np. BLE), skrypt i tak czeka na koniec procesu
    return r


def install_kind():
    """Jak ta instalacja sie aktualizuje: windows (instalator uruchamiany z programu), linux-server (timer systemd z GitHuba),
    git (klon repozytorium: git pull) albo zip (rozpakowany ZIP bez instalatora)."""
    git = os.path.isdir(os.path.join(BASE, ".git"))
    if updater.can_apply(BASE):
        return "windows"
    if sys.platform.startswith("linux") and git and glob.glob("/etc/systemd/system/*-update.timer"):
        return "linux-server"
    return "git" if git else "zip"


def _run(cmd):
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=4, cwd=BASE)
        return r.stdout.strip()
    except Exception:
        return ""


async def op_update_status(body):
    kind = install_kind()
    out = {"version": APP_VERSION, "result": updater.last_result(DATA), "can_apply": updater.can_apply(BASE), "kind": kind, "platform": sys.platform}
    if kind == "windows":
        out["auto_update"] = bool(CFG.get("auto_update", True))
        out["auto_checked"] = AUTO_UPD["checked"]
        out["auto_note"] = AUTO_UPD["note"]
    try:
        with open(os.path.join(BASE, "VERSION"), encoding="utf-8") as f:
            out["disk_version"] = f.read().strip()
        out["restart_needed"] = bool(out["disk_version"]) and out["disk_version"] != APP_VERSION  # pliki na dysku sa nowsze niz dzialajacy proces
    except OSError:
        pass
    if kind in ("git", "linux-server"):
        out["git_head"] = await asyncio.to_thread(_run, ["git", "rev-parse", "--short", "HEAD"])
    if kind == "linux-server":
        timer = os.path.basename(sorted(glob.glob("/etc/systemd/system/*-update.timer"))[0])
        active = await asyncio.to_thread(_run, ["systemctl", "is-active", timer])
        bad = os.path.expanduser("~/.meshcore-bad-commit")
        out["auto"] = {"timer": timer, "active": active == "active", "bad": open(bad).read().strip()[:7] if os.path.exists(bad) else None}
    return out


async def read_contacts_config(d):
    async with d.lock:
        a = await d.mc.commands.get_autoadd_config()
        try:
            await d.mc.commands.send_appstart()  # odswieza self_info (m.in. tryb recznego dodawania)
        except Exception:
            pass
        uptime = None
        try:
            st = await d.mc.commands.get_stats_core()
            if st is not None and st.type == EventType.STATS_CORE:
                uptime = (st.payload or {}).get("uptime_secs")
        except Exception:
            pass
    if a is None or a.type == EventType.ERROR:
        raise ValueError(tr("radio nie zwróciło konfiguracji auto-dodawania (starszy firmware?)"))
    pl = a.payload or {}
    si = getattr(d.mc, "self_info", None) or {}
    contacts = list(d.mc.contacts.values())
    return {"name": si.get("name"), "autoadd": {"config": pl.get("config"), "max_hops": pl.get("max_hops"), "flags": autoadd_flags(pl.get("config"))},
            "manual_add": bool(si.get("manual_add_contacts")), "contacts": len(contacts), "max_contacts": d.max_contacts,
            "favourites": sum(1 for c in contacts if (c.get("flags") or 0) & 1), "channels": sum(1 for n in d.chan_names if n),
            "max_channels": d.max_channels, "uptime": uptime, "device": d.id}


async def op_contacts_config_get(body):
    return await read_contacts_config(dev_of(body))


async def op_contacts_config_set(body):
    """Ustawia auto-dodawanie kontaktow (nadpisywanie najstarszych, typy, limit hopow) i tryb reczny; zwraca stan odczytany z radia."""
    if IS_REMOTE.get():
        raise ValueError(tr("zmiana konfiguracji jest niedostępna przy dostępie zdalnym"))
    d = dev_of(body)
    flags = body.get("flags") or {}
    n = 0
    for k, b in AUTOADD_BITS:
        if flags.get(k):
            n |= b
    hops = body.get("max_hops")
    hops = None if hops in (None, "") else max(0, min(64, int(hops)))
    async with d.lock:
        r = await d.mc.commands.set_autoadd_config(n, hops)
        if not ok_event(r):
            raise ValueError(tr("błąd: {why}", why=r.type))
        if body.get("manual_add") is not None:
            si = getattr(d.mc, "self_info", None) or {}
            r2 = await d.mc.commands.set_other_params(bool(body["manual_add"]), int(si.get("telemetry_mode_base", 0)), int(si.get("telemetry_mode_loc", 0)),
                                                      int(si.get("telemetry_mode_env", 0)), int(si.get("adv_loc_policy", 0)))
            if not ok_event(r2):
                raise ValueError(tr("błąd: {why}", why=r2.type))
    out = await read_contacts_config(d)
    try:
        await d.snapshot(record_only=True)
    except Exception:
        pass
    return out


async def op_radio_events(body):
    """Ostatnie zdarzenia radia (zniknely kontakty i kanaly, restarty, przywrocenia); device=all: ze wszystkich urzadzen."""
    dev = str(body.get("device") or "all")
    lim = max(1, min(500, int(body.get("limit") or 100)))
    q, args = "select id, ts, device, kind, data from radio_events", []
    if dev != "all":
        q += " where device=?"
        args.append(dev)
    rows = db.execute(q + " order by ts desc limit ?", args + [lim]).fetchall()
    out = []
    for i, ts, device, kind, data in rows:
        try:
            dd = json.loads(data or "{}")
        except ValueError:
            dd = {}
        out.append({"id": i, "ts": ts, "device": device, "kind": kind, "data": dd})
    return out


async def op_radio_history(body):
    """Migawki stanu radia (liczba kontaktow i kanalow, czas pracy) od najnowszej."""
    dev = str(body.get("device") or "")
    rows = db.execute("select ts, contacts, max_contacts, channels, max_channels, uptime from radio_state where device=? order by ts desc limit ?",
                      (dev, max(1, min(60, int(body.get("limit") or 30))))).fetchall()
    return [dict(zip(("ts", "contacts", "max_contacts", "channels", "max_channels", "uptime"), r)) for r in rows]


async def op_state(body):
    return {"version": APP_VERSION, "devices": [d.info() for d in devices.values()], "rpt_name": CFG["rpt_name"],
            "watched": CFG.get("watched") or [],
            "auto_position_lookup": CFG.get("auto_position_lookup", True), "bot_channel": CFG["bot_channel"], "bot_channel_auto": next((i for i in (bot_index(dv) for dv in devices.values()) if i is not None), CFG["bot_channel"]), "home": CFG["home"]}


async def op_devices_scan(body):
    from bleak import BleakScanner
    found = await BleakScanner.discover(timeout=float(body.get("timeout", 7)), return_adv=True)
    known = {d.addr.upper(): d.id for d in devices.values()}
    out = []
    for addr, (dev, adv) in found.items():
        name = dev.name or adv.local_name or ""
        if not name.startswith("MeshCore"):
            continue
        out.append({"address": addr.upper(), "name": name, "rssi": adv.rssi, "known": known.get(addr.upper())})
    return sorted(out, key=lambda x: -(x["rssi"] or -999))


async def op_device_pair(body):
    if sys.platform == "win32":
        return await pair_windows(body)
    if sys.platform.startswith("linux"):
        return await pair_linux(str(body["address"]), str(body["pin"]).strip())
    raise ValueError(tr("parowanie z PIN-em nie jest dostępne na tym systemie"))


async def pair_linux(address, pin):
    """Parowanie z PIN-em przez BlueZ: tymczasowy agent podaje PIN z ekranu radia, resztę robi system (jednorazowo na urządzenie)."""
    from bleak import BleakScanner
    from dbus_fast import BusType
    from dbus_fast.aio import MessageBus
    from dbus_fast.errors import DBusError
    from dbus_fast.service import ServiceInterface, method
    if not pin.isdigit():
        raise ValueError(tr("PIN to same cyfry (z ekranu urządzenia)"))

    class Agent(ServiceInterface):
        def __init__(self):
            super().__init__("org.bluez.Agent1")

        @method()
        def Release(self):
            pass

        @method()
        def RequestPinCode(self, device: "o") -> "s":  # noqa: F821
            return pin

        @method()
        def RequestPasskey(self, device: "o") -> "u":  # noqa: F821
            return int(pin)

        @method()
        def DisplayPasskey(self, device: "o", passkey: "u", entered: "q"):  # noqa: F821
            pass

        @method()
        def DisplayPinCode(self, device: "o", pincode: "s"):  # noqa: F821
            pass

        @method()
        def RequestConfirmation(self, device: "o", passkey: "u"):  # noqa: F821
            pass

        @method()
        def RequestAuthorization(self, device: "o"):  # noqa: F821
            pass

        @method()
        def AuthorizeService(self, device: "o", uuid: "s"):  # noqa: F821
            pass

        @method()
        def Cancel(self):
            pass

    async def find():
        dev = await BleakScanner.find_device_by_address(address, timeout=15)
        if dev is None:
            raise ValueError(tr("Bluetooth tego komputera nie widzi urządzenia (włącz je, zbliż i odłącz od telefonu)"))
        return dev.details["path"]

    async def iface(bus, path, name):
        intro = await bus.introspect("org.bluez", path)
        return bus.get_proxy_object("org.bluez", path, intro).get_interface(name)

    agent_path = "/meshcore/agent"
    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    registered = False
    try:
        path = await find()
        device = await iface(bus, path, "org.bluez.Device1")
        if await device.get_paired():  # stare parowanie (np. po zmianie PIN-u): kasujemy i parujemy od nowa
            adapter = await iface(bus, path.rsplit("/", 1)[0], "org.bluez.Adapter1")
            await adapter.call_remove_device(path)
            await asyncio.sleep(2)
            path = await find()
            device = await iface(bus, path, "org.bluez.Device1")
        bus.export(agent_path, Agent())
        mgr = await iface(bus, "/org/bluez", "org.bluez.AgentManager1")
        await mgr.call_register_agent(agent_path, "KeyboardOnly")
        registered = True
        await mgr.call_request_default_agent(agent_path)
        try:
            await asyncio.wait_for(device.call_pair(), 60)
        except DBusError as e:
            if "AlreadyExists" not in str(e.type):
                raise ValueError(tr("parowanie nieudane: {why}; sprawdź PIN z ekranu urządzenia", why=e.text or e.type))
        await device.set_trusted(True)
        try:
            await device.call_disconnect()  # radio przyjmuje jednego klienta: zwalniamy je dla programu
        except Exception:
            pass
    except asyncio.TimeoutError:
        raise ValueError(tr("parowanie nieudane: brak odpowiedzi urządzenia (60 s)"))
    finally:
        if registered:
            try:
                mgr = await iface(bus, "/org/bluez", "org.bluez.AgentManager1")
                await mgr.call_unregister_agent(agent_path)
            except Exception:
                pass
        bus.disconnect()
    return {"paired": True}


async def pair_windows(body):
    from winrt.windows.devices.bluetooth import BluetoothLEDevice
    from winrt.windows.devices.enumeration import DevicePairingKinds, DevicePairingProtectionLevel
    addr = int(body["address"].replace(":", ""), 16)
    pin = str(body["pin"])
    dev = await BluetoothLEDevice.from_bluetooth_address_async(addr)
    if dev is None:
        raise ValueError(tr("Windows nie widzi tego urządzenia (włącz je, zrób skan)"))
    info = dev.device_information
    if info.pairing.is_paired:
        r = await info.pairing.unpair_async()
        dev.close()
        await asyncio.sleep(3)
        dev = await BluetoothLEDevice.from_bluetooth_address_async(addr)
        info = dev.device_information
    cp = info.pairing.custom

    def on_req(sender, args):
        if args.pairing_kind == DevicePairingKinds.PROVIDE_PIN:
            args.accept(pin)
        else:
            args.accept()
    cp.add_pairing_requested(on_req)
    res = await cp.pair_async(DevicePairingKinds.PROVIDE_PIN | DevicePairingKinds.CONFIRM_ONLY,
                              DevicePairingProtectionLevel.ENCRYPTION_AND_AUTHENTICATION)
    dev.close()
    st = int(res.status)
    if st not in (0, 3):  # 0 = Paired, 3 = AlreadyPaired
        raise ValueError(tr("parowanie nieudane (kod {code}); sprawdź PIN z ekranu urządzenia", code=st))
    return {"paired": True}


def slug(name):
    s = re.sub(r"[^a-z0-9]+", "", name.lower())[:12] or "dev"
    base, i = s, 2
    while s in devices:
        s = f"{base}{i}"
        i += 1
    return s


async def op_device_add(body):
    addr = str(body.get("address") or "").strip().upper()
    if not addr:
        raise ValueError(tr("podaj adres Bluetooth (użyj skanowania urządzeń)"))
    if any(d.addr.upper() == addr for d in devices.values()):
        raise ValueError(tr("to urządzenie jest już na liście"))
    cfg = {"id": slug(body.get("name") or "dev"), "name": body.get("name") or addr, "address": addr, "enabled": True}
    if body.get("bot_only"):  # od pierwszego polaczenia: bez wczytywania kontaktow, wiadomosci z kolejki radia i obcych kanalow
        cfg["bot_only"] = True
        CFG["bot"] = dict(bot_cfg(), device=cfg["id"])
    CFG["devices"].append(cfg)
    save_config()
    add_device_obj(cfg)
    return {"id": cfg["id"]}


async def restart_supervisor(d):
    """Przerywa biezaca probe laczenia (inaczej dokonczylaby sie i polaczyla wylaczone radio), rozlacza i startuje od nowa."""
    if d.task:
        d.task.cancel()
        await asyncio.gather(d.task, return_exceptions=True)
    await d.disconnect()
    if d.enabled:
        d.status, d.stage, d.since = "connecting", "ble", now()
    else:
        d.status, d.stage = "disabled", ""
    d.err, d.retry_at = "", 0.0
    await d.push_status()
    d.task = asyncio.get_running_loop().create_task(d.supervisor())


async def op_device_update(body):
    d = devices.get(body["device"])
    if d is None:
        raise ValueError(tr("nieznane urządzenie"))
    cfgd = next(x for x in CFG["devices"] if x["id"] == d.id)
    if "name" in body and body["name"]:
        d.name = cfgd["name"] = body["name"]
    if "address" in body and body["address"]:
        d.addr = cfgd["address"] = body["address"].upper()
        await d.disconnect()
    if "bot_only" in body and bool(body["bot_only"]) != d.bot_only:
        d.bot_only = cfgd["bot_only"] = bool(body["bot_only"])
        if d.bot_only:  # jedno radio bota: wskazujemy je w ustawieniach bota
            CFG["bot"] = dict(bot_cfg(), device=d.id)
        if d.connected():  # tryb zmienia sposob laczenia (kontakty), wiec laczymy od nowa
            async with d.switch_lock:
                await restart_supervisor(d)
    if "slow_read" in body:
        d.slow = cfgd["slow_read"] = bool(body["slow_read"])
        if d.connected() and not d.cont.get("complete") and d.cont_task:  # odczyt trwa: zacznij od nowa w wybranym trybie
            d.cont_task.cancel()
            d.cont_task = asyncio.create_task(d.contacts_loop())
    if "enabled" in body:
        async with d.switch_lock:
            on = bool(body["enabled"])
            if on != d.enabled:
                d.enabled = cfgd["enabled"] = on
                await restart_supervisor(d)
    save_config()
    await d.push_status()
    return True


async def op_device_reconnect(body):
    """Przerywa biezaca (albo czekajaca) probe i laczy od zera, bez restartu programu."""
    d = devices.get(body["device"])
    if d is None:
        raise ValueError(tr("nieznane urządzenie"))
    if not d.enabled:
        raise ValueError(tr("urządzenie jest wyłączone: najpierw je włącz"))
    async with d.switch_lock:
        await restart_supervisor(d)
    return True


async def op_device_remove(body):
    d = devices.pop(body["device"], None)
    if d is None:
        raise ValueError(tr("nieznane urządzenie"))
    if d.task:
        d.task.cancel()
    await d.disconnect()
    CFG["devices"] = [x for x in CFG["devices"] if x["id"] != d.id]
    save_config()
    await broadcast({"type": "devices_changed"})
    return True


# ---------------------------------------------------------------- API: wiadomosci
async def op_messages(body):
    q = "select id,ts,kind,chan,peer,sender,text,hops,snr,direction,devices,status,info,via,chan_key from messages"
    cond, args = [], []
    if body.get("kind") == "chan":
        ck = channel_key_of(body.get("device"), body.get("chan", 0))
        if ck:  # kanal wskazany miejscem w wybranym radiu, historia wg jego klucza
            cond.append("kind='chan' and (chan_key=? or (chan_key is null and chan=?))")
            args += [ck, body.get("chan", 0)]
        else:
            cond.append("kind='chan' and chan=?")
            args.append(body.get("chan", 0))
    elif body.get("kind") == "dm":
        cond.append("kind='dm' and peer like ?")
        args.append((body.get("peer") or "") + "%")
        me = identity_of(body.get("device"))
        if me:
            cond.append("(me=? or me is null)")
            args.append(me)
    limit = int(body.get("limit", 200))
    if body.get("from_id"):  # skok z wyszukiwarki: historia od chwili tuz przed wskazana wiadomoscia
        cond.append("ts >= (select ts from messages where id=?) - 600")
        args.append(int(body["from_id"]))
        limit = 5000
    if cond:
        q += " where " + " and ".join(cond)
    q += " order by ts desc limit ?"
    args.append(limit)
    cols = ["id", "ts", "kind", "chan", "peer", "sender", "text", "hops", "snr", "direction", "devices",
            "status", "info", "via", "chan_key"]
    out = [dict(zip(cols, r)) for r in db.execute(q, args)][::-1]
    for m in out:
        if m["kind"] == "dm":
            m["peer_name"] = peer_name(m["peer"]) or (m["sender"] if m["direction"] == "in" else m["peer"])
        if m["info"]:
            try:
                m["info"] = json.loads(m["info"])
            except Exception:
                m["info"] = None
    return out


def channel_names_by_id():
    """Nazwy kanalow wg identyfikatora klucza (z wszystkich radiow), do wynikow wyszukiwania."""
    out = {}
    for dv in devices.values():
        for n, i in zip(getattr(dv, "chan_names", None) or [], getattr(dv, "chan_ids", None) or []):
            if n and i:
                out.setdefault(i, n)
    return out


async def op_msg_search(body):
    """Wyszukiwanie w historii wiadomosci: wszystkie slowa musza wystapic (bez rozrozniania wielkosci liter),
    opcjonalnie rodzaj (kanal/prywatne), kanal, nadawca i daty. Tylko odczyt."""
    words = (body.get("q") or "").lower().split()
    sender = (body.get("sender") or "").strip().lower()
    if not words and not sender:
        raise ValueError(tr("wpisz szukany tekst albo nadawcę"))
    if words and sum(len(w) for w in words) < 2:
        raise ValueError(tr("szukany tekst jest za krótki (min. 2 znaki)"))
    esc = lambda w: w.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    cond, args = [], []
    for w in words:
        cond.append("ulower(text) like ? escape '\\'")
        args.append("%" + esc(w) + "%")
    if sender:
        cond.append("(ulower(sender) like ? escape '\\' or ulower(peer) like ? escape '\\')")
        args += ["%" + esc(sender) + "%"] * 2
    if body.get("kind") in ("chan", "dm"):
        cond.append("kind=?")
        args.append(body["kind"])
    if body.get("chan_key"):
        cond.append("chan_key=?")
        args.append(str(body["chan_key"]))
    if body.get("from_ts"):
        cond.append("ts>=?")
        args.append(float(body["from_ts"]))
    if body.get("to_ts"):
        cond.append("ts<=?")
        args.append(float(body["to_ts"]))
    where = " where " + " and ".join(cond)
    total = db.execute("select count(*) from messages" + where, args).fetchone()[0]
    limit = max(1, min(int(body.get("limit", 100)), 500))
    cols = ["id", "ts", "kind", "chan", "chan_key", "peer", "sender", "text", "direction"]
    rows = [dict(zip(cols, r)) for r in db.execute(
        "select " + ",".join(cols) + " from messages" + where + " order by ts desc limit ?", args + [limit])]
    names = channel_names_by_id()
    for m in rows:
        if m["kind"] == "dm":
            m["peer_name"] = peer_name(m["peer"]) or (m["sender"] if m["direction"] == "in" else m["peer"])
        else:
            m["chan_name"] = names.get(m["chan_key"]) or ""
    return {"total": total, "rows": rows}


def peer_name(prefix):
    prefix = (prefix or "").lower()
    if not prefix:
        return None
    for pk, c in all_contacts().items():
        if pk.lower().startswith(prefix):
            return c.get("adv_name")
    return None


async def op_dm_peers(body):
    me = identity_of(body.get("device"))  # bez urzadzenia: rozmowy wszystkich naszych kluczy
    rows = db.execute("select peer, max(ts), count(*), "
                      "max(case when direction='in' and sender!='' then sender end) "
                      "from messages where kind='dm' and (? is null or me=? or me is null) group by peer order by max(ts) desc",
                      (me, me)).fetchall()
    return [{"peer": r[0], "ts": r[1], "n": r[2], "name": peer_name(r[0]) or r[3]} for r in rows]


def check_text_len(text, limit):
    n = len(str(text).encode("utf-8"))
    if n > limit:
        raise ValueError(tr("wiadomość za długa o {over} B (limit {limit} B)", over=n - limit, limit=limit))


async def op_send_chan(body):
    d = dev_of(body, tx=True)
    check_text_len(body["text"], 160 - len(f"{d.mc.self_info.get('name', '')}: ".encode("utf-8")))
    t0 = now()
    async with d.lock:
        r = await d.mc.commands.send_chan_msg(int(body["chan"]), body["text"])
    if not ok_event(r):
        raise ValueError(tr("nie wysłano: {why}", why=r.type))
    me = d.mc.self_info.get("name", "ja")
    msg = await store_message(d.id, "chan", int(body["chan"]), "", me, body["text"],
                              0, None, "out", int(time.time()))
    if msg:
        asyncio.create_task(track_chan(d, msg["id"], me, body["text"], t0))
    return {"sent_at": t0}


# ---------------------------------------------------------------- bot na kanale (opcjonalny, domyslnie wylaczony)
BOT_CMDS = ("ping", "path", "status", "czas", "help")
BOT_ALIAS = {"patch": "path", "trasa": "path"}  # literowka i polska nazwa
BOT_LOG = collections.deque(maxlen=200)
BOT_LAST = {"chan": 0.0, "user": {}}


def bot_cfg():
    c = {"enabled": False, "device": "", "channel": "", "prefix": "!", "cmds": {}, "cool_chan": 30, "cool_user": 60,
         "ignore_bots": True, "ignore": [], "rpt": "", "tz": "pl", "need_heard": True, "answer_own": False, "max_hour": 20}
    c.update(CFG.get("bot") or {})
    c["cmds"] = {k: bool((c.get("cmds") or {}).get(k, True)) for k in BOT_CMDS}
    try:
        c["max_hour"] = max(1, min(int(c.get("max_hour", 20)), 120))
    except (TypeError, ValueError):
        c["max_hour"] = 20
    return c


def bot_hour_count(d):
    """Ile wiadomosci kanalowych wyslalo to radio w ostatniej godzinie (z bazy, wiec licznik przezywa restart programu)."""
    return db.execute("select count(*) from messages where kind='chan' and direction='out' and via=? and ts>?", (d.id, now() - 3600)).fetchone()[0]


def bot_log(kind, sender, cmd, note, reply=""):
    BOT_LOG.append({"ts": now(), "kind": kind, "sender": sender, "cmd": cmd, "note": note, "reply": reply})
    asyncio.create_task(broadcast({"type": "bot_log"}))


def fit_bytes(text, limit):
    text = " ".join(str(text).split())
    while len(text.encode("utf-8")) > limit:
        text = text[:-1]
    return text


def pl_time(ts):
    """Czas polski (CET/CEST wg reguly UE: od ostatniej niedzieli marca do ostatniej niedzieli pazdziernika, 01:00 UTC), bez bazy stref czasowych."""
    import datetime as dt
    u = dt.datetime.fromtimestamp(ts, dt.timezone.utc)

    def last_sun(m):
        d = dt.datetime(u.year, m, 31, 1, tzinfo=dt.timezone.utc)
        while d.weekday() != 6:
            d -= dt.timedelta(days=1)
        return d

    dst = last_sun(3) <= u < last_sun(10)
    return u + dt.timedelta(hours=2 if dst else 1), "CEST" if dst else "CET"


def bot_status_text(c):
    """Stan naszego repeatera z zebranych probek (nic nie idzie przez radio)."""
    contacts = all_contacts()
    ct = contacts.get(c["rpt"]) if c.get("rpt") else next((x for x in contacts.values() if x.get("adv_name") == CFG.get("rpt_name")), None)
    if not ct:
        return "brak wskazanego repeatera"
    k8, name = ct["public_key"][:8], ct.get("adv_name") or "rpt"
    rows = db.execute("select ts,noise,recv,errors,bat from samples where device=? and ts>? order by ts", ("rpt:" + k8, now() - 3600)).fetchall()
    last = rows[-1] if rows else db.execute("select ts,noise,recv,errors,bat from samples where device=? order by ts desc limit 1", ("rpt:" + k8,)).fetchone()
    if not last:
        return f"{name}: brak danych"
    parts = [name]
    if last[4]:
        parts.append(f"bat {last[4] / 1000:.2f}V")
    if last[1] is not None:
        parts.append(f"szum {last[1]:.0f}dBm")
    dr = de = 0
    if len(rows) > 1 and None not in (rows[0][2], rows[-1][2], rows[0][3], rows[-1][3]):
        dr, de = rows[-1][2] - rows[0][2], rows[-1][3] - rows[0][3]
    if dr >= 0 and de >= 0 and dr + de > 0:
        parts.append(f"CRC 1h {100 * de / (dr + de):.0f}%")
    st = (RPT_LAST.get(k8) or {}).get("data") or {}
    if st.get("uptime"):
        up = int(st["uptime"])
        parts.append(f"up {up // 86400}d{up % 86400 // 3600}h")
    parts.append(f"sprzed {int((now() - last[0]) / 60)} min")
    return ", ".join(parts)


def short_name(n, limit=14):
    """Nazwa wezla do krotkiej odpowiedzi: bez emoji i dopisku RPT, przycieta."""
    n = re.sub(r"[^\w\s.\-+*#&()/]", "", str(n or "?"), flags=re.U)  # emoji i symbole zajmuja po kilka bajtow
    n = re.sub(r"[\s_\-]*RPT\b", "", n, flags=re.I).strip(" -_") or "?"
    return n[:limit]


def ping_text(sender, hops, snr):
    """Odpowiedz na !ping: krotka. Kto, ile skokow, SNR."""
    if hops is not None and int(hops) >= 64:  # 255 = zapisana trasa (liczby skokow nie da sie odczytac): nie pokazujemy "255 hop"
        hops = None
    out = f"\U0001F3D3 @[{sender}] pong!"
    out += " bezpośrednio" if hops == 0 else f" {hops} hop" if hops is not None else ""
    return out + (f" | SNR {snr:g} dB" if snr is not None else "")


def path_text(sender, hops, snr, names=None, km=None):
    """Odpowiedz na !path: trasa przez przemienniki i odleglosc do nadawcy (gdy znamy). Dlugie nazwy i trasy skracamy, zeby calosc
    miescila sie w wiadomosci kanalowej."""
    if hops is not None and int(hops) >= 64:
        hops = None
    bits = []
    if snr is not None:
        bits.append(f"SNR {snr:g} dB")
    if km is not None:
        bits.append(f"\U0001F4CD {km:.1f} km")
    out = ""
    for lim in (14, 11, 8, 6):
        out = f"\U0001F4E1 @[{sender}]"
        if hops == 0:
            out += " bezpośrednio, bez przemienników"
        elif names:
            nm = [short_name(x, lim) for x in names]
            if len(nm) > 4:
                nm = nm[:2] + ["…"] + nm[-1:]
            out += f" {hops} hop: " + " > ".join(nm)
        elif hops is not None:
            out += f" {hops} hop, trasa nieznana"
        out += (" | " + " | ".join(bits)) if bits else ""
        if len(out.encode("utf-8")) <= 128:
            break
    return out


def chan_packet_route(msg):
    """Repeatery na trasie przychodzacej wiadomosci kanalowej, z dziennika odbioru radia, ktore ja odebralo (typ GRP_TXT=5, ta sama liczba
    hopow i SNR). Gdy nie ma jednego pewnego trafienia, zwraca None: wolimy nic nie pokazac niz zgadywac."""
    try:
        hops, snr, t = msg.get("hops"), msg.get("snr"), now()
        if hops is None or not (0 < int(hops) < 64):
            return None
        res, cands, by_text = hop_resolver(), [], []
        target = f"{msg.get('sender')}: {msg.get('text')}" if msg.get("sender") and msg.get("text") else None
        for did in str(msg.get("devices") or "").split(","):
            d = devices.get(did)
            for e in (getattr(d, "rx_recent", None) or []):
                if t - e["ts"] > 180 or e.get("ptype") is None or int(e["ptype"]) != 5 or not e.get("hash8"):
                    continue
                if len(split_path(e["path"], e["psize"])) != int(hops):
                    continue
                if target and target in (e.get("blob") or ""):  # ta sama tresc: jednoznaczne, w przeciwienstwie do dopasowania po SNR
                    by_text.append(e)
                if snr is not None and e.get("snr") is not None and abs(float(e["snr"]) - float(snr)) > 0.5:
                    continue
                cands.append(e)
        if by_text:  # na ruchliwym kanale wiele pakietow ma te same hopy i SNR (ostatni repeater ten sam), wiec tresc jest pewniejsza
            cands = by_text
        if len({e["hash8"] for e in cands}) != 1:
            return None
        first = min(cands, key=lambda e: e["ts"])
        names = []
        for h in split_path(first["path"], first["psize"]):
            k = res(h)
            row = db.execute("select name from nodes where key=?", (k,)).fetchone() if k else None
            # nieznany albo niejednoznaczny skok: zamiast "?" podajemy sam skrot (da sie go sprawdzic np. na Letsmesh)
            names.append((row[0] if row and row[0] else None) or next((n for n in resolve_hash(h) if n), None) or h)
        return names
    except Exception:
        return None


def sender_km(sender, ref):
    """Odleglosc w linii prostej od nas do nadawcy, gdy jego pozycja jest znana (jedna pasujaca nazwa w bazie wezlow)."""
    if not ref or not sender:
        return None
    pos = {(r[0], r[1]) for r in db.execute("select lat, lon from nodes where name=?", (sender,)) if valid_pos(r[0], r[1])}
    if len(pos) != 1:
        return None
    la, lo = next(iter(pos))
    return hav(ref["lat"], ref["lon"], la, lo)[0]


def bot_answer(cmd, msg, c, d=None):
    sender = msg.get("sender") or "?"
    if cmd == "ping":
        return ping_text(sender, msg.get("hops"), msg.get("snr"))
    if cmd == "path":
        ref = (d.home() if d else None) or CFG.get("home")
        return path_text(sender, msg.get("hops"), msg.get("snr"), chan_packet_route(msg), sender_km(sender, ref))
    if cmd == "status":
        return bot_status_text(c)
    if cmd == "czas":
        t, z = pl_time(now()) if c.get("tz", "pl") == "pl" else (__import__("datetime").datetime.now(), "")
        return f"Czas: {t:%d.%m.%Y %H:%M} {z}".strip()
    if cmd == "help":
        return "Komendy: " + " ".join(c["prefix"] + k for k in BOT_CMDS if c["cmds"].get(k))
    return ""


def bot_target(c):
    """(radio, numer miejsca kanalu) albo (None, None), gdy bot nie moze teraz odpowiadac."""
    d = devices.get(c.get("device"))
    if not d or not d.mc or not d.connected():
        return None, None
    names = list(getattr(d, "chan_names", None) or [])
    return (d, names.index(c["channel"])) if c.get("channel") in names else (d, None)


def bot_delay(hops):
    """Zwloka przed odpowiedzia: 4 s + 2 s na hop (max 8 hopow) + losowe 0-2 s; bez znanej liczby hopow jak dla 3."""
    try:
        h = int(hops)
    except (TypeError, ValueError):
        h = 3
    h = 3 if h < 0 or h >= 64 else min(h, 8)
    return 4 + 2 * h + random.uniform(0, 2)


async def bot_on_message(msg):
    try:
        c = bot_cfg()
        if not c["enabled"]:
            return
        d, idx = bot_target(c)
        if d is None or idx is None:
            return
        if now() - getattr(d, "connected_at", 0) < 30:  # tuz po polaczeniu radio oddaje zalegle wiadomosci: nie odpowiadamy na stare
            return
        ck = channel_key_of(d.id, idx)
        if (msg.get("chan_key") or None) != ck:
            return
        text = (msg.get("text") or "").strip()
        if not text.startswith(c["prefix"]):
            return
        sender = msg.get("sender") or "?"
        own = {dv.mc.self_info.get("name") for dv in devices.values() if dv.mc and getattr(dv.mc, "self_info", None)}
        low = sender.lower()
        if sender == (d.mc.self_info or {}).get("name"):  # radio bota nigdy nie odpowiada samemu sobie
            return
        if sender in own and not c.get("answer_own"):  # inne nasze radia: domyslnie ignorowane (mozna wlaczyc, np. do testow z Lily)
            return
        cmd = text[len(c["prefix"]):].split(" ", 1)[0].lower()
        cmd = BOT_ALIAS.get(cmd, cmd)
        if c["ignore_bots"] and "bot" in low:
            bot_log("skip", sender, cmd, "nadawca wygląda na bota")
            return
        if low in {x.lower() for x in c.get("ignore") or []}:
            bot_log("skip", sender, cmd, "nadawca na liście ignorowanych")
            return
        if cmd not in BOT_CMDS or not c["cmds"].get(cmd):
            return  # nieznanych i wylaczonych komend nie komentujemy, zeby nie zasmiecac kanalu
        if bot_hour_count(d) >= c["max_hour"]:  # twardy bezpiecznik, gdyby ktos (np. obcy bot) wciagal nas w wymiane
            bot_log("skip", sender, cmd, f"limit godzinowy odpowiedzi ({c['max_hour']}/h)")
            return
        t = now()
        if t - BOT_LAST["chan"] < c["cool_chan"]:
            bot_log("skip", sender, cmd, "limit odpowiedzi na kanale")
            return
        if t - BOT_LAST["user"].get(low, 0) < c["cool_user"]:
            bot_log("skip", sender, cmd, "limit dla tego nadawcy")
            return
        prev = (BOT_LAST["chan"], BOT_LAST["user"].get(low))
        BOT_LAST["chan"] = t
        BOT_LAST["user"][low] = t
        await asyncio.sleep(bot_delay(msg.get("hops")))  # zwloka rosnie z liczba hopow: fala flood musi przycichnac, inaczej odpowiedz koliduje z powtorzeniami (brak echa)
        seen = RX_SEEN.get(msg.get("id")) or {}
        if bot_hour_count(d) >= c["max_hour"]:  # w trakcie zwloki mogly dojsc inne odpowiedzi
            BOT_LAST["chan"] = prev[0]
            if prev[1] is None:
                BOT_LAST["user"].pop(low, None)
            else:
                BOT_LAST["user"][low] = prev[1]
            bot_log("skip", sender, cmd, f"limit godzinowy odpowiedzi ({c['max_hour']}/h)")
            return
        if c.get("need_heard", True) and d.id not in seen:  # odpowiadamy tylko na to, co uslyszalo radio bota (inaczej hopy i SNR dotyczylyby innego radia)
            BOT_LAST["chan"] = prev[0]
            if prev[1] is None:
                BOT_LAST["user"].pop(low, None)
            else:
                BOT_LAST["user"][low] = prev[1]
            bot_log("skip", sender, cmd, "radio bota nie usłyszało tej wiadomości")
            return
        if d.id in seen:  # odczyt z radia bota, nie z tego, ktore uslyszalo jako pierwsze
            msg = dict(msg, hops=seen[d.id][0], snr=seen[d.id][1], devices=d.id)
        reply = bot_answer(cmd, msg, c, d)
        me = d.mc.self_info.get("name", "bot")
        reply = fit_bytes(reply, 160 - len(f"{me}: ".encode("utf-8")) - 2)
        if not reply:
            return
        t0 = now()
        async with d.lock:
            r = await d.mc.commands.send_chan_msg(idx, reply)
        if not ok_event(r):
            bot_log("error", sender, cmd, f"nie wysłano: {r.type}")
            return
        out = await store_message(d.id, "chan", idx, "", me, reply, 0, None, "out", int(time.time()))
        if out:
            asyncio.create_task(track_chan(d, out["id"], me, reply, t0))
        bot_log("reply", sender, cmd, "", reply)
    except Exception as e:
        bot_log("error", "", "", str(e)[:120])


async def op_bot_get(body):
    c = bot_cfg()
    devs = [{"id": d.id, "name": d.name, "connected": bool(d.mc and d.connected()), "channels": [n for n in (getattr(d, "chan_names", None) or []) if n]} for d in devices.values()]
    rpts = [{"key": pk, "name": ct.get("adv_name") or pk[:8]} for pk, ct in all_contacts().items() if ct.get("type") in (2, 3)]
    rpts.sort(key=lambda x: x["name"].lower())
    d, idx = bot_target(c)
    problem = ""  # co konkretnie uniemozliwia odpowiadanie (pusty = nic)
    if not c.get("device") or c["device"] not in devices:
        problem = tr("nie wskazano radia bota")
    elif d is None:
        problem = tr("radio bota nie jest połączone")
    elif not c.get("channel"):
        problem = tr("nie wskazano kanału")
    elif idx is None:
        problem = tr("to radio nie ma kanału {name}", name=c["channel"])
    for x in devs:
        dv = devices[x["id"]]
        si = (dv.mc.self_info if dv.mc and getattr(dv.mc, "self_info", None) else None) or {}
        x["bot_only"] = bool(dv.bot_only)
        x["lat"], x["lon"] = si.get("adv_lat"), si.get("adv_lon")
    return {"cfg": c, "devices": devs, "rpts": rpts, "cmds": list(BOT_CMDS), "log": list(BOT_LOG)[-60:][::-1],
            "ready": d is not None and idx is not None, "problem": problem, "rpt_name": CFG.get("rpt_name")}


async def op_bot_set(body):
    c = bot_cfg()
    for k in ("device", "channel", "rpt"):
        if k in body:
            c[k] = str(body[k] or "")
    if "prefix" in body:
        p = str(body["prefix"] or "")
        if not (1 <= len(p) <= 3) or any(ch.isspace() for ch in p):
            raise ValueError(tr("prefiks to 1–3 znaki bez spacji"))
        c["prefix"] = p
    if "cmds" in body:
        c["cmds"] = {k: bool((body["cmds"] or {}).get(k)) for k in BOT_CMDS}
    for k, lo in (("cool_chan", 10), ("cool_user", 20)):
        if k in body:
            c[k] = max(lo, min(int(body[k]), 3600))
    if "ignore_bots" in body:
        c["ignore_bots"] = bool(body["ignore_bots"])
    if "need_heard" in body:
        c["need_heard"] = bool(body["need_heard"])
    if "answer_own" in body:
        c["answer_own"] = bool(body["answer_own"])
    if "max_hour" in body:
        c["max_hour"] = max(1, min(int(body["max_hour"]), 120))
    if "ignore" in body:
        c["ignore"] = [x.strip() for x in (body["ignore"] if isinstance(body["ignore"], list) else str(body["ignore"]).split(",")) if x.strip()][:50]
    if "enabled" in body:
        c["enabled"] = bool(body["enabled"])
    if c["enabled"]:
        d = devices.get(c["device"])
        if not d or not d.mc or not d.connected():
            raise ValueError(tr("wskazane radio nie jest połączone"))
        if c["channel"] not in (getattr(d, "chan_names", None) or []):
            raise ValueError(tr("to radio nie ma kanału {name}", name=c["channel"]))
        if not any(c["cmds"].values()):
            raise ValueError(tr("włącz przynajmniej jedną komendę"))
    CFG["bot"] = c
    save_config()
    bot_log("info", "", "", "bot włączony" if c["enabled"] else "bot wyłączony" if "enabled" in body else "zapisano ustawienia")
    return await op_bot_get({})


async def op_bot_preview(body):
    """Pokazuje, co bot odpowiedzialby na komende, niczego nie wysylajac."""
    c = bot_cfg()
    cmd = str(body.get("cmd") or "").lower()
    if cmd not in BOT_CMDS:
        raise ValueError(tr("nieznana komenda"))
    if cmd == "path":  # przyklad z trasa i odlegloscia, zeby pokazac, jak wyglada pelna odpowiedz
        return {"reply": path_text("Przykład", 3, 7.5, ["WAW-RAKOW-RPT", "GROCHOW-SZEMBEKA-RPT", "WN Kabaty ☀️"], 12.4)}
    return {"reply": bot_answer(cmd, {"sender": "Przykład", "snr": 7.5, "hops": 2}, c)}


# ---------------------------------------------------------------- radio bota: kreator konfiguracji
WIZ_KEYS = {}  # token -> {"prv": bajty 64, "pub": bajty 32}; klucz prywatny nigdy nie opuszcza serwera


def gen_identity():
    """Nowa tozsamosc MeshCore: Ed25519, klucz prywatny 64 B w formacie radia (skalar po 'clamp' + druga polowa SHA-512 z ziarna).
    Pierwszy bajt klucza publicznego nie moze byc 00 ani FF (zarezerwowane). Starannie unikamy zbieznosci skrotu z repeaterami
    i innymi wezlami, ktore program zna (to ma znaczenie przy trasach)."""
    from Crypto.PublicKey import ECC
    rows = db.execute("select key, type from nodes").fetchall()
    rpt1 = {r[0][:2] for r in rows if r[1] in (2, 3)}
    all2 = {r[0][:4] for r in rows}
    best = None
    for _ in range(5000):
        seed = os.urandom(32)
        pub = ECC.construct(curve="Ed25519", seed=seed).public_key().export_key(format="raw")
        if pub[0] in (0x00, 0xFF) or pub[:2].hex() in all2:
            continue
        if best is None:
            best = (seed, pub)
        if pub[:1].hex() not in rpt1:  # idealnie: pierwszy bajt nie wystepuje wsrod znanych repeaterow
            best = (seed, pub)
            break
    if best is None:
        raise ValueError(tr("nie udało się wylosować klucza"))
    seed, pub = best
    h = hashlib.sha512(seed).digest()
    a = bytearray(h[:32])
    a[0] &= 248
    a[31] &= 63
    a[31] |= 64
    return bytes(a) + h[32:], pub


async def op_bot_identity_new(body):
    prv, pub = gen_identity()
    token = os.urandom(8).hex()
    WIZ_KEYS[token] = {"prv": prv, "pub": pub}
    while len(WIZ_KEYS) > 5:
        WIZ_KEYS.pop(next(iter(WIZ_KEYS)))
    return {"token": token, "pub": pub.hex(), "short": pub.hex()[:8]}  # klucz prywatny zostaje na serwerze


async def op_bot_radio_read(body):
    """Co teraz ma radio (do kreatora): nazwa, klucz, parametry, kanaly."""
    d = dev_of(body)
    async with d.lock:
        cfg = await read_config(d)
    si = cfg.get("self") or {}
    return {"name": si.get("name"), "pubkey": cfg.get("pubkey"), "radio": [si.get("radio_freq"), si.get("radio_bw"), si.get("radio_sf"), si.get("radio_cr")],
            "tx": si.get("tx_power"), "lat": si.get("adv_lat"), "lon": si.get("adv_lon"),
            "scope": (cfg.get("scope") or {}).get("scope_name"), "path_hash_mode": cfg.get("path_hash_mode"),
            "autoadd": (cfg.get("autoadd") or {}).get("config"), "manual_add": si.get("manual_add_contacts"),
            "channels": [c["name"] for c in cfg["channels"] if c["name"]], "bot_only": d.bot_only}


def bot_profile_file(d, cfg, key):
    data = {"version": 1, "kind": "bot", "created": time.strftime("%Y-%m-%d %H:%M:%S"), "device": d.name,
            "address": d.addr, "config": cfg, "contacts": [], "private_key": key}
    fn = f"bot_{safe_name(d.id)}_{time.strftime('%Y%m%d_%H%M%S')}{'_KEY' if key else ''}.json"
    with open(os.path.join(BACKUPS, fn), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, default=str)
    return fn


async def bot_profile_save(d, with_key=True):
    async with d.lock:
        cfg = await read_config(d, with_secrets=True)
        key = None
        if with_key:
            try:
                r = await d.mc.commands.export_private_key()
                if r.type == EventType.PRIVATE_KEY:
                    key = r.payload["private_key"]
                    key = key.hex() if isinstance(key, (bytes, bytearray)) else key
            except Exception:
                key = None
    return bot_profile_file(d, cfg, key), bool(key)


async def op_bot_profile_save(body):
    if IS_REMOTE.get():
        raise ValueError(tr("kopia z kluczem prywatnym jest niedostępna przy dostępie zdalnym"))
    d = dev_of(body)
    fn, has_key = await bot_profile_save(d)
    return {"file": fn, "has_key": has_key}


async def op_bot_radio_restore(body):
    """Odtwarza profil bota (ustawienia, kanaly, klucz) z kopii typu 'bot' w podlaczonym radiu i oznacza je jako radio bota."""
    d = dev_of(body)
    p = backup_path(body["file"])
    with open(p, encoding="utf-8") as f:
        j = json.load(f)
    if j.get("kind") != "bot":
        raise ValueError(tr("to nie jest kopia profilu bota"))
    what = {"settings": True, "channels": True, "key": bool(j.get("private_key") and body.get("key", True))}
    cfgd = next(x for x in CFG["devices"] if x["id"] == d.id)
    d.bot_only = cfgd["bot_only"] = True
    CFG["bot"] = dict(bot_cfg(), device=d.id)
    save_config()
    res = await op_backup_restore({"device": d.id, "file": body["file"], "what": what})
    await d.push_status()
    return res


def wiz_say(st, text, ok=True):
    st["log"].append({"t": time.strftime("%H:%M:%S"), "s": text, "ok": ok})


async def wiz_push(st, done=False):
    await broadcast({"type": "bot_wizard", "id": st["id"], "log": st["log"], "done": done, "ok": st.get("ok", True)})


async def run_bot_wizard(d, plan, st):
    """Kolejne kroki konfiguracji radia bota. Nic nie nadaje, poza opcjonalnym jednym anonsem na koncu."""
    c = d.mc.commands
    src = devices.get(plan.get("source")) if plan.get("source") else None
    expect_pub = None
    own_si = d.mc.self_info or {}
    own_pos = valid_pos(own_si.get("adv_lat"), own_si.get("adv_lon"))  # pozycja, ktora radio juz ma: zostaje (chyba ze wpisano inna)

    async def step(label, coro):
        try:
            r = await coro
            good = r is None or ok_event(r) or getattr(r, "type", None) in (EventType.OK, EventType.PRIVATE_KEY)
            wiz_say(st, f"{label}: " + ("OK" if good else str(getattr(r, "type", r))), good)
            await wiz_push(st)
            return good
        except Exception as e:
            wiz_say(st, f"{label}: " + tr("błąd: {why}", why=e), False)
            await wiz_push(st)
            return False

    try:
        wiz_say(st, tr("kopia zabezpieczająca obecnego stanu radia"))
        try:
            fn, hk = await bot_profile_save(d)
            wiz_say(st, tr("zapisano kopię {file}{key}", file=fn, key=" " + (tr("(z kluczem)") if hk else tr("(bez klucza: radio go nie wydało)"))))
        except Exception as e:
            wiz_say(st, tr("kopia nieudana: {why}", why=e), False)
            st["ok"] = False
            return
        await wiz_push(st)
        async with d.lock:
            if not await step(tr("nazwa radia"), c.set_name(plan["name"])):
                st["ok"] = False
                return
            if src is not None and plan.get("copy_params"):
                async with src.lock:
                    scfg = await read_config(src, with_secrets=True)
                si = scfg.get("self") or {}
                if si.get("radio_freq"):
                    await step(tr("parametry radiowe"), c.set_radio(si["radio_freq"], si["radio_bw"], si["radio_sf"], si["radio_cr"]))
                if si.get("tx_power"):
                    await step(tr("moc nadawania"), c.set_tx_power(si["tx_power"]))
                if si.get("adv_lat") is not None and not own_pos:
                    await step(tr("pozycja"), c.set_coords(si["adv_lat"], si["adv_lon"]))
                if (scfg.get("scope") or {}).get("scope_name"):
                    await step(tr("zakres (scope)"), c.set_default_flood_scope(scfg["scope"]["scope_name"]))
                if scfg.get("path_hash_mode") is not None:
                    await step(tr("tryb haszy ścieżki"), c.set_path_hash_mode(int(scfg["path_hash_mode"])))
            else:
                scfg = None
            if plan.get("lat") is not None and plan.get("lon") is not None:  # wlasna pozycja nadpisuje skopiowana
                await step(tr("pozycja (wpisana)"), c.set_coords(float(plan["lat"]), float(plan["lon"])))
            # zawsze: bot nie zbiera kontaktow
            await step(tr("bez automatycznego dodawania kontaktów"), c.set_autoadd_config(0))
            cur = dict(d.mc.self_info or {})  # telemetria zostaje jak w radiu; pozycja w anonsach zawsze wlaczona (bot bez pozycji nie ma sensu)
            await step(tr("tryb ręcznego dodawania i pozycja w anonsach"), c.set_other_params(True, int(cur.get("telemetry_mode_base", 0)), int(cur.get("telemetry_mode_loc", 0)),
                                                                                              int(cur.get("telemetry_mode_env", 0)), 1))
            want = [n for n in plan.get("channels") or [] if n]
            if want:
                if scfg is None and src is not None:
                    async with src.lock:
                        scfg = await read_config(src, with_secrets=True)
                have = await read_channels(d.mc, d.max_channels)
                slots = {x["name"]: x["idx"] for x in have if x["name"]}
                free = [x["idx"] for x in have if not x["name"]]
                for n in want:
                    sec = next((x["secret"] for x in (scfg or {}).get("channels", []) if x["name"] == n and x["secret"]), None)
                    if not sec:
                        wiz_say(st, tr("kanał {name}: brak klucza w radiu źródłowym", name=n), False)
                        continue
                    idx = slots.get(n, free.pop(0) if free else None)
                    if idx is None:
                        wiz_say(st, tr("kanał {name}: brak wolnego miejsca w radiu", name=n), False)
                        continue
                    await step(tr("kanał {name}", name=n), c.set_channel(idx, n, bytes.fromhex(sec)))
        if plan.get("clear_contacts"):
            try:
                async with d.lock:
                    await d.mc.ensure_contacts(follow=True)
                    keys = list(d.mc.contacts.keys())
                    n = 0
                    for k in keys:
                        r = await d.mc.commands.remove_contact(k)
                        n += ok_event(r)
                        await asyncio.sleep(0.4)
                wiz_say(st, tr("usunięto kontaktów z radia: {n} z {total}", n=n, total=len(keys)))
            except Exception as e:
                wiz_say(st, tr("czyszczenie kontaktów: {why}", why=e), False)
            await wiz_push(st)
        cfgd = next(x for x in CFG["devices"] if x["id"] == d.id)
        d.bot_only = cfgd["bot_only"] = True
        CFG["bot"] = dict(bot_cfg(), device=d.id)
        save_config()
        wiz_say(st, tr("radio oznaczone jako tylko dla bota"))
        tok = plan.get("identity")
        if tok and tok != "keep":
            k = WIZ_KEYS.get(tok)
            if not k:
                wiz_say(st, tr("klucz wygasł: wylosuj go ponownie"), False)
                st["ok"] = False
                return
            expect_pub = k["pub"].hex()
            async with d.lock:
                good = await step(tr("wgranie nowego klucza"), c.import_private_key(k["prv"]))
                if good:
                    await c.reboot()
            if not good:
                st["ok"] = False
                return
            wiz_say(st, tr("radio się restartuje, czekam na ponowne połączenie"))
            await wiz_push(st)
            await asyncio.sleep(8)
            t_end = now() + 120
            while now() < t_end and not (d.connected() and d.status == "connected"):
                await asyncio.sleep(2)
            if not d.connected():
                wiz_say(st, tr("radio nie połączyło się ponownie w 2 minuty: połącz je ręcznie i sprawdź klucz"), False)
                st["ok"] = False
                return
            got = str((d.mc.self_info or {}).get("public_key") or "").lower()
            if got == expect_pub:
                wiz_say(st, tr("klucz zweryfikowany: {k}…", k=got[:8]))
            else:
                wiz_say(st, tr("KLUCZ SIĘ NIE ZGADZA (oczekiwano {a}…, jest {b}…)", a=expect_pub[:8], b=got[:8]), False)
                st["ok"] = False
                return
            WIZ_KEYS.pop(tok, None)
        if plan.get("advert"):
            try:
                async with d.lock:
                    r = await c.send_advert(flood=True)
                wiz_say(st, tr("anons (flood): {result}", result=r.type.name), ok_event(r))
            except Exception as e:
                wiz_say(st, tr("anons: {why}", why=e), False)
        try:
            fn, hk = await bot_profile_save(d)
            wiz_say(st, tr("zapisano profil bota {file}", file=fn))
        except Exception as e:
            wiz_say(st, tr("zapis profilu bota: {why}", why=e), False)
    except Exception as e:
        traceback.print_exc()
        wiz_say(st, tr("błąd kreatora: {why}", why=e), False)
        st["ok"] = False
    finally:
        st["ok"] = st.get("ok", True) and all(x["ok"] for x in st["log"])  # każdy nieudany krok (też nieprzerywający) to „z uwagami"
        wiz_say(st, tr("gotowe") if st["ok"] else tr("zakończono z uwagami: sprawdź dziennik powyżej"), st["ok"])
        await wiz_push(st, True)
        await d.push_status()
        await broadcast({"type": "devices_changed"})


async def op_bot_radio_apply(body):
    d = dev_of(body)
    plan = body.get("plan") or {}
    name = str(plan.get("name") or "").strip()
    if not name or len(name.encode("utf-8")) > 31:
        raise ValueError(tr("nazwa radia: 1–31 bajtów"))
    plan["name"] = name
    for k, lim in (("lat", 90), ("lon", 180)):  # pozycja wpisana recznie: obie wspolrzedne albo zadna
        v = plan.get(k)
        if v in (None, ""):
            plan[k] = None
            continue
        try:
            plan[k] = float(str(v).replace(",", "."))
        except ValueError:
            raise ValueError(tr("pozycja: wpisz liczby (np. 52.2297 i 21.0122)"))
        if abs(plan[k]) > lim:
            raise ValueError(tr("pozycja poza zakresem"))
    if (plan["lat"] is None) != (plan["lon"] is None):
        raise ValueError(tr("pozycja: podaj obie współrzędne albo żadnej"))
    own = d.mc.self_info or {}
    if plan["lat"] is None and not valid_pos(own.get("adv_lat"), own.get("adv_lon")):  # bot bez pozycji nie ma sensu
        sdev = devices.get(plan.get("source")) if plan.get("source") and plan.get("copy_params") else None
        ssi = (sdev.mc.self_info or {}) if sdev is not None and sdev.mc else {}
        if not valid_pos(ssi.get("adv_lat"), ssi.get("adv_lon")):
            raise ValueError(tr("to radio nie ma pozycji, a bot bez pozycji nie ma sensu: wpisz szerokość i długość"))
    src = plan.get("source")
    if src and (src not in devices or not devices[src].connected() or src == d.id):
        raise ValueError(tr("radio źródłowe musi być połączone i inne niż konfigurowane"))
    if plan.get("channels") and not src:
        raise ValueError(tr("żeby skopiować kanały, wskaż radio źródłowe"))
    st = {"id": int(now() * 1000), "log": [], "ok": True}
    asyncio.create_task(run_bot_wizard(d, plan, st))
    return {"id": st["id"]}


async def send_dm_tracked(d, c, text):
    t0 = now()
    ts = int(time.time())
    msg = await store_message(d.id, "dm", None, c["public_key"][:12], d.mc.self_info.get("name", "ja"),
                              text, 0, None, "out", ts)
    if msg is None:
        raise ValueError(tr("ta sama wiadomość została już wysłana w tej samej sekundzie"))
    asyncio.create_task(send_dm_attempts(d, c, text, msg["id"], ts))
    return {"sent_at": t0, "max_attempts": DM_MAX_ATTEMPTS}


async def op_send_dm(body):
    d = dev_of(body, tx=True)
    check_text_len(body["text"], 158)
    peer = str(body["peer"]).lower()
    if d.cont.get("complete", True) and not any(k.startswith(peer) for k in d.mc.contacts):
        row = db.execute("select key,name from nodes where key like ?", (peer + "%",)).fetchone()
        if row:  # wezel znany programowi, ale nie temu radiu: interfejs pyta, czy go dopisac
            return {"missing": {"key": row[0], "name": row[1] or row[0][:8]}}
    return await send_dm_tracked(d, d.contact(body["peer"]), body["text"])


async def op_msg_retry(body):
    """Ponawia wiadomosc prywatna bez ACK: kasuje zapamietana trase (wymusza flood) i wysyla jeszcze raz."""
    d = dev_of(body, tx=True)
    row = db.execute("select peer, text, me from messages where id=? and kind='dm' and direction='out'",
                     (int(body["id"]),)).fetchone()
    if not row:
        raise ValueError(tr("nie ma takiej wiadomości"))
    if row[2] and identity_of(d.id) and row[2] != identity_of(d.id):
        raise ValueError(tr("tę wiadomość wysłało radio z innym kluczem"))
    c = d.contact(row[0])
    async with d.lock:
        await d.mc.commands.reset_path(c)
    return await send_dm_tracked(d, c, row[1])


async def op_advert(body):
    d = dev_of(body)  # anons radia bota wolno wyslac (pojedynczy, z kreatora albo recznie); automatycznych nie ma
    async with d.lock:
        r = await d.mc.commands.send_advert(flood=bool(body.get("flood", True)))
    if not ok_event(r):
        raise ValueError(tr("błąd: {why}", why=r.type))
    return {"sent_at": now()}


async def op_advert_all(body):
    res = {}
    for d in devices.values():
        if d.connected() and not d.bot_only:  # radio bota nie bierze udzialu w zbiorczych anonsach
            try:
                async with d.lock:
                    r = await d.mc.commands.send_advert(flood=bool(body.get("flood", True)))
                res[d.id] = r.type.name
            except Exception as e:
                res[d.id] = str(e)
    return res


# ---------------------------------------------------------------- API: kontakty
async def op_contacts(body):
    return dev_of(body).contacts()


async def op_contact_raw(body):
    d = dev_of(body)
    c = dict(d.contact(body["key"]))
    c["path_resolved"] = []
    if (c.get("out_path_len") or -1) > 0:
        size = int(c.get("out_path_hash_len") or c.get("path_hash_len") or 1)
        c["path_resolved"] = resolve_path(str(c.get("out_path") or ""), size)
    return c


async def op_contact_remove(body):
    d = dev_of(body)
    c = d.contact(body["key"])
    async with d.lock:
        r = await d.mc.commands.remove_contact(c)
        if ok_event(r):
            d.expected_gone.add(c["public_key"][:12])
            d.mc._contacts.pop(c["public_key"], None)  # biblioteka sama nie usuwa; wezel zostaje w bazie programu
    if not ok_event(r):
        raise ValueError(tr("błąd: {why}", why=r.type))
    return True


async def op_contact_fav(body):
    d = dev_of(body)
    c = d.contact(body["key"])
    flags = c.get("flags") or 0
    flags = (flags | 1) if body.get("fav") else (flags & ~1)
    async with d.lock:
        r = await d.mc.commands.change_contact_flags(c, flags)
        await d.mc.ensure_contacts(follow=True)
    if not ok_event(r):
        raise ValueError(tr("błąd: {why}", why=r.type))
    return True


async def op_contact_reset_path(body):
    d = dev_of(body)
    c = d.contact(body["key"])
    async with d.lock:
        r = await d.mc.commands.reset_path(c)
        await d.mc.ensure_contacts(follow=True)
    return {"ok": ok_event(r)}


async def op_contacts_copy(body):
    src, dst = devices[body["from"]], devices[body["to"]]
    if not (src.connected() and dst.connected()):
        raise ValueError(tr("oba urządzenia muszą być połączone"))
    only_fav = body.get("only_fav", True)
    n = 0
    for c in list(src.mc.contacts.values()):
        if only_fav and not ((c.get("flags") or 0) & 1):
            continue
        c = dict(c)
        c["out_path_len"] = -1
        c["out_path"] = ""
        c.setdefault("out_path_hash_mode", 0)
        async with dst.lock:
            r = await dst.mc.commands.add_contact(c)
        if ok_event(r):
            n += 1
        await asyncio.sleep(1.2)
    async with dst.lock:
        await dst.mc.ensure_contacts(follow=True)
    return {"copied": n}


# ---------------------------------------------------------------- API: dodawanie kontaktow i QR
def qr_svg(text):
    import segno
    s = segno.make(text, error="m").svg_inline(scale=1, border=3, dark="#000000", light="#ffffff")
    m = re.match(r'<svg width="(\d+)" height="(\d+)"', s)
    if m:  # viewBox zamiast stalych wymiarow: kod skaluje sie do szerokosci okna
        s = s.replace(m.group(0), f'<svg viewBox="0 0 {m.group(1)} {m.group(2)}" preserveAspectRatio="xMidYMid meet" '
                                  f'shape-rendering="crispEdges"', 1)
    return s


async def op_qr(body):
    return {"svg": qr_svg(body["text"])}


async def op_contact_uri(body):
    """Link meshcore:// i kod QR: wlasnego wezla (bez key) albo wybranego kontaktu."""
    d = dev_of(body)
    key = None
    name = d.mc.self_info.get("name")
    if body.get("key"):
        c = d.contact(body["key"])
        key, name = c["public_key"], c.get("adv_name")
    async with d.lock:
        r = await d.mc.commands.export_contact(key)
    if r.type != EventType.CONTACT_URI:
        raise ValueError(tr("nie udało się wyeksportować: {why}", why=r.type))
    uri = r.payload["uri"]
    return {"name": name, "uri": uri, "svg": qr_svg(uri)}


def parse_contact_text(text):
    """meshcore://<hex karty> | samo hex | meshcore://contact/add?name=..&public_key=..&type=.. -> (card_bytes|None, dict|None)"""
    from urllib.parse import urlparse, parse_qs, unquote
    t = (text or "").strip().strip('"').strip()
    if not t:
        raise ValueError(tr("pusty tekst"))
    if re.match(r"https?://", t, re.I):  # link z analizatora: z niego bierzemy tylko klucz publiczny, reszte program zna z anonsow
        u = urlparse(t)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        pk = (q.get("public_key") or q.get("key") or "").lower()
        if not re.fullmatch(r"[0-9a-f]{64}", pk):
            m = re.search(r"(?<![0-9a-fA-F])([0-9a-fA-F]{64})(?![0-9a-fA-F])", u.path)
            pk = m.group(1).lower() if m else ""
        if not pk:
            raise ValueError(tr("nie rozpoznano linku kontaktu (brak public_key)"))
        path = u.path.lower()
        return None, {"public_key": pk, "adv_name": None, "type": 2 if "repeater" in path else 3 if "room" in path else 4 if "sensor" in path else None}
    if t.lower().startswith("meshcore://"):
        rest = t[len("meshcore://"):]
        if re.fullmatch(r"[0-9a-fA-F]+", rest):
            return bytes.fromhex(rest), None
        u = urlparse(t)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        pk = (q.get("public_key") or q.get("key") or "").lower()
        if len(pk) != 64:
            raise ValueError(tr("nie rozpoznano linku kontaktu (brak public_key)"))
        name = unquote(q.get("name", "")) or None
        return None, {"public_key": pk, "adv_name": name, "type": int(q["type"]) if q.get("type") else None}
    if re.fullmatch(r"[0-9a-fA-F]+", t) and len(t) % 2 == 0:
        return bytes.fromhex(t), None
    raise ValueError(tr("to nie wygląda na link meshcore:// ani kartę kontaktu (hex)"))


async def op_contact_import(body):
    d = dev_of(body)
    card, ct = parse_contact_text(body["text"])
    info = {}
    if ct is not None:  # sam klucz z linku: nazwe, typ, pozycje i czas anonsu bierzemy z bazy wezlow (z anonsow z poprawnym podpisem)
        row = db.execute("select name,type,lat,lon,adv_ts from nodes where key=?", (ct["public_key"],)).fetchone()
        has_pos = bool(row and valid_pos(row[2], row[3]))
        if body.get("lookup") and not has_pos:  # brak pozycji w bazie: na zadanie pytamy Litescope (wysyla klucz publiczny wezla)
            try:
                found = await litescope_lookup(ct["public_key"])
            except ValueError:
                found = None
            if found:
                apply_lookup(found)
                row = db.execute("select name,type,lat,lon,adv_ts from nodes where key=?", (ct["public_key"],)).fetchone()
                has_pos = bool(row and valid_pos(row[2], row[3]))
        ct.update({"adv_name": ct.get("adv_name") or (row[0] if row and row[0] else ct["public_key"][:8]),
                   "type": ct.get("type") or (row[1] if row and row[1] else 1),
                   "adv_lat": float(row[2]) if has_pos else 0.0, "adv_lon": float(row[3]) if has_pos else 0.0,
                   "last_advert": int(row[4]) if row and row[4] else int(time.time())})
        info = {"name": ct["adv_name"], "has_position": has_pos, "from_db": bool(row), "looked_up": bool(body.get("lookup")) and bool(row)}
    async with d.lock:
        if card is not None:
            r = await d.mc.commands.import_contact(card)
        else:
            ct.update({"flags": 0, "out_path_len": -1, "out_path": "", "out_path_hash_mode": 0, "lastmod": int(time.time())})
            r = await d.mc.commands.add_contact(ct)
        ok = ok_event(r)
        if ok:
            await asyncio.sleep(1)
    if not ok:
        raise ValueError(tr("urządzenie odrzuciło kontakt: {why} (lista pełna albo niepoprawna karta?)", why=r.type))
    await sync_contacts(d)  # pelny odczyt tabeli, nie przyrostowy
    return {"ok": True, "contacts": len(d.mc.contacts), **info}


async def read_profile(d):
    """Czyta z podlaczonego radia cala konfiguracje (bez kluczy) i zapamietuje ja w pamieci i w pliku konfiguracji."""
    try:
        async with d.lock:
            cfg = await read_config(d)
        si, di = cfg["self"], cfg.get("device_info") or {}
        d.profile = {
            "read_at": int(now()), "name": si.get("name"), "pubkey": (si.get("public_key") or cfg.get("pubkey") or "")[:16],
            "radio": [si.get("radio_freq"), si.get("radio_bw"), si.get("radio_sf"), si.get("radio_cr")], "tx": si.get("tx_power"),
            "lat": si.get("adv_lat"), "lon": si.get("adv_lon"), "firmware": di.get("ver"), "build": di.get("fw_build"), "model": di.get("model"),
            "max_contacts": di.get("max_contacts"), "max_channels": di.get("max_channels"),
            "autoadd": (cfg.get("autoadd") or {}).get("config") if isinstance(cfg.get("autoadd"), dict) else cfg.get("autoadd"),
            "scope": (cfg.get("scope") or {}).get("scope_name") if isinstance(cfg.get("scope"), dict) else cfg.get("scope"),
            "path_hash_mode": cfg.get("path_hash_mode") if not isinstance(cfg.get("path_hash_mode"), dict) else cfg["path_hash_mode"].get("mode"),
            "manual_add": bool(si.get("manual_add_contacts")), "multi_acks": si.get("multi_acks"), "adv_loc_policy": si.get("adv_loc_policy"),
            "custom_vars": cfg.get("custom_vars") or {}, "channels": [c["name"] for c in cfg["channels"] if c["name"]], "contacts": len(d.mc.contacts)}
        d.profile["channels_idx"] = [c["name"] for c in cfg["channels"]]  # z zachowaniem numerow miejsc
        while d.profile["channels_idx"] and not d.profile["channels_idx"][-1]:
            d.profile["channels_idx"].pop()
        for e in CFG["devices"]:
            if e.get("id") == d.id:
                e["profile"] = d.profile
        save_config()
        await d.push_status()
    except Exception:
        traceback.print_exc()


async def read_contact_table(d, timeout):
    """Jeden odczyt tabeli kontaktow. Biblioteka konczy go dopiero po koncowym komunikacie radia; gdy ten zginie, a wszystkie zapowiedziane
    kontakty juz sa (przez CONTACTS_DONE_S bez zmian), bierzemy to, co dotarlo, zamiast czekac na limit bezczynnosci.
    Zwraca (kontakty, ile radio zapowiedzialo) albo zglasza blad."""
    reader = getattr(d.mc, "_reader", None)
    task = asyncio.ensure_future(d.mc.commands.get_contacts(lastmod=0, timeout=timeout))
    seen, since = -1, time.monotonic()
    while not task.done():
        await asyncio.wait({task}, timeout=1.0)
        got = getattr(reader, "contacts", None) or {}
        exp = int(getattr(reader, "contact_nb", 0) or 0)
        if len(got) != seen:
            seen, since = len(got), time.monotonic()
        elif exp and len(got) >= exp and not task.done() and time.monotonic() - since >= CONTACTS_DONE_S:
            early = dict(got)
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            return early, exp
    r = task.result()
    if r is None or r.type == EventType.ERROR or not isinstance(r.payload, dict):
        raise ValueError(tr("błąd: {why}", why=getattr(r, "type", "brak odpowiedzi")))
    return r.payload, int(getattr(reader, "contact_nb", 0) or 0)


def contact_diag(d, how, expected, secs):
    """Opis nieudanego odczytu kontaktow: czy radio skonczylo samo (koniec komunikatu) czy sie urwalo, ile kontaktow dotarlo, ktore
    ostatnie, ktorych brakuje wzgledem ostatniej pelnej migawki i ile ma lastmod=0 (takich radio moze nie wysylac)."""
    reader = getattr(d.mc, "_reader", None)
    got = getattr(reader, "contacts", None) or {}
    vals = list(got.values())
    last = [(x.get("adv_name") or x.get("public_key", "")[:8]) for x in vals[-3:]]
    missing = []
    try:
        row = db.execute("select keys from radio_state where device=? order by ts desc limit 1", (d.id,)).fetchone()
        have = {k[:12] for k in got}
        missing = [k for k in json.loads(row[0] or "[]") if k not in have] if row else []
    except Exception:
        pass
    return {"how": how, "n": len(got), "expected": expected, "secs": round(secs, 1), "kb": round(len(got) * 148 / 1024, 1),
            "last": last, "lastmod0": sum(1 for x in vals if not x.get("lastmod")),
            "lastmod_small": sum(1 for x in vals if 0 < (x.get("lastmod") or 0) < 1_000_000_000),  # ustawione zegarem sprzed synchronizacji czasu
            "lastmod_max": max((x.get("lastmod") or 0) for x in vals) if vals else 0,
            "missing": len(missing), "missing_names": [node_name_for(k) for k in missing[:8]]}


async def fetch_missing(d, expected):
    """Wolny odczyt: brakujace kontakty prosimy o jeden po drugim (CMD_GET_CONTACT_BY_KEY) z przerwami, zamiast jednego dlugiego
    strumienia, ktorego slaby adapter nie nadaza odebrac. Kandydaci: kontakty z ostatniej migawki radia i z bazy wezlow."""
    have = set(d.mc._contacts)
    prefixes = []
    try:
        row = db.execute("select keys from radio_state where device=? order by ts desc limit 1", (d.id,)).fetchone()
        prefixes = json.loads(row[0] or "[]") if row else []
    except Exception:
        pass
    known = [r[0] for r in db.execute("select key from nodes")]
    by_prefix = {k[:12]: k for k in known}
    cand = [by_prefix[p] for p in prefixes if p in by_prefix and by_prefix[p] not in have]
    seen = set(cand)
    cand += [k for k in known if k not in have and k not in seen]
    got = tried = 0
    for k in cand[:SLOW_MAX_TRY]:
        if len(d.mc._contacts) >= expected or not d.connected():
            break
        tried += 1
        try:
            async with d.lock:
                r = await d.mc.commands.send(bytes([30]) + bytes.fromhex(k), [EventType.NEXT_CONTACT, EventType.ERROR], timeout=3)
        except Exception:
            r = None
        if r is not None and r.type == EventType.NEXT_CONTACT and isinstance(r.payload, dict) and r.payload.get("public_key"):
            d.mc._contacts[r.payload["public_key"]] = r.payload
            got += 1
        await asyncio.sleep(SLOW_PAUSE_S)
    print(f"[{d.name}] wolny odczyt: dobrano {got} kontaktow pojedynczo (zapytan: {tried}), razem {len(d.mc._contacts)} z {expected}", flush=True)
    return got


async def sync_contacts(d, timeout=None):
    """Czyta cala tabele kontaktow radia, usuwa z pamieci programu te, ktorych radio juz nie ma, i zapisuje wszystko w bazie wezlow.
    Przy wolnym odczycie (ustawienie urzadzenia) czyta po jednym radiu naraz, a to, co strumien zgubil, dobiera pojedynczo."""
    if getattr(d, "slow", False):
        async with SLOW_GATE:
            return await _sync_contacts(d, timeout)
    return await _sync_contacts(d, timeout)


async def _sync_contacts(d, timeout=None):
    timeout = timeout or CONTACTS_IDLE_S
    fresh, expected = {}, 0
    for _ in range(3):  # radio zapowiada liczbe kontaktow; niepelny odczyt (zgubione ramki BLE) powtarzamy
        try:
            async with d.lock:
                fresh, expected = await read_contact_table(d, timeout)
        except ValueError:  # odczyt urwal sie w polowie; przy wolnym odczycie to, co dotarlo, uzupelniamy pojedynczo
            reader = getattr(d.mc, "_reader", None)
            expected = int(getattr(reader, "contact_nb", 0) or 0)
            if not (getattr(d, "slow", False) and expected and d.mc._contacts):
                raise
            fresh = dict(getattr(reader, "contacts", None) or {})
        if len(fresh) >= expected:
            break
        if getattr(d, "slow", False) and expected:
            await fetch_missing(d, expected)
            if len(d.mc._contacts) >= expected:
                break
    complete = len(fresh) >= expected
    union = False
    if not complete and expected and len(d.mc._contacts) >= expected:
        # radio w kazdej probie pomija inny zestaw kontaktow, ale biblioteka zbiera je ze wszystkich prob: suma pokrywa zapowiedziana
        # liczbe, wiec odczyt jest kompletny. Na takiej sumie niczego nie usuwamy (stale = pusta lista).
        fresh, complete, union = dict(d.mc._contacts), True, True
    stale = [k for k in list(d.mc._contacts) if k not in fresh] if complete and not union else []  # nic nie usuwamy na podstawie niepelnego odczytu
    for k in stale:
        d.mc._contacts.pop(k, None)
    for k, c in fresh.items():
        node_upsert(k, c.get("adv_name"), c.get("type"), c.get("adv_lat"), c.get("adv_lon"), c.get("last_advert"), c.get("flags"))
    db.commit()
    if complete:
        d.last_sync = now()
    return {"in_radio": len(fresh), "max": d.max_contacts, "pruned": len(stale), "complete": complete, "union": union,
            "known": db.execute("select count(*) from nodes").fetchone()[0]}


async def op_contacts_sync(body):
    return await sync_contacts(dev_of(body))


async def op_nodes(body):
    """Wszystkie wezly znane programowi, z oznaczeniem, czy sa teraz w tabeli radia wybranego urzadzenia.
    source='all': tabele wszystkich polaczonych radiow razem (wybrane urzadzenie ma pierwszenstwo)."""
    d = dev_of(body)
    live = [d] + [x for x in devices.values() if x is not d and x.mc is not None and x.connected() and x.status == "connected"]
    every = body.get("source") == "all"
    radio, owner = {}, {}
    for x in (live if every else [d]):
        for k, c in x.mc.contacts.items():
            if k not in radio:
                radio[k], owner[k] = c, x.id
    h, out = d.home(), []
    for k, name, typ, lat, lon, ls, ts, flags, heard, pos_src in db.execute("select key,name,type,lat,lon,last_seen,adv_ts,flags,heard,pos_src from nodes"):
        c = radio.get(k)
        if c:
            name, typ, flags = c.get("adv_name") or name, c.get("type", typ), c.get("flags", flags)
            if valid_pos(c.get("adv_lat"), c.get("adv_lon")):
                lat, lon, pos_src = c["adv_lat"], c["adv_lon"], None  # radio ma pozycje z anonsu
            ts = c.get("last_advert") or ts
        dist = az = None
        if h and valid_pos(lat, lon):
            dist, az = hav(h["lat"], h["lon"], lat, lon)
        out.append({"key": k, "name": name, "type": typ, "fav": bool((flags or 0) & 1), "last_advert": ts or None, "last_seen": ls,
                    "lat": lat or 0, "lon": lon or 0, "path": c.get("out_path_len") if c else None, "dist": dist, "az": az,
                    "in_radio": c is not None, "heard": heard, "pos_src": pos_src,
                    "dev": owner.get(k), "radios": [x.id for x in live if k in x.mc.contacts]})
    return {"nodes": out, "in_radio": len(radio), "max": d.max_contacts, "last_sync": d.last_sync, "adverts": ADV_STATS,
            "loading": None if d.cont.get("complete") else {"loaded": d.cont.get("loaded", 0), "of": d.cont.get("of", 0), "retry_in": max(0, int(d.cont["retry_at"] - now())) if d.cont.get("retry_at") else None,
                        "stall": (d.cont.get("diag") or {}).get("n")}}


POS_CYCLE_S = 600
POS_RETRY_S = 86400
_lookup_tried = {}  # klucz -> kiedy ostatnio pytalismy (takze gdy Litescope nie zna wezla)


async def fill_positions(limit=10, only=None, force=False):
    """Kontaktom w radiu bez pozycji szuka pozycji: najpierw w bazie wezlow (z anonsow), potem w Litescope, i dopisuje ja do radia.
    Ulubionych nie zapisujemy do radia z komputera (zapis flagi ulubionego potrafil wywolac awarie firmware), zostaja w bazie programu."""
    res = {"looked_up": 0, "found": 0, "written": 0, "fav_skipped": 0, "names": [], "missing": 0}
    devs = [d for d in devices.values() if d.mc is not None and d.connected() and d.status == "connected"]
    t = now()
    lookups, writes, seen = [], [], set()
    for d in devs:
        for k, c in list(d.mc.contacts.items()):
            if only is not None and k not in only:
                continue
            if valid_pos(c.get("adv_lat"), c.get("adv_lon")):
                continue
            res["missing"] += 1
            row = db.execute("select lat,lon from nodes where key=?", (k,)).fetchone()
            if row and valid_pos(row[0], row[1]):
                writes.append((d, k))  # baza zna pozycje, a radio nie
            elif k not in seen and (force or t - _lookup_tried.get(k, 0) > POS_RETRY_S):
                seen.add(k)
                lookups.append(k)
    for k in lookups[:limit]:
        _lookup_tried[k] = now()
        try:
            info = await litescope_lookup(k)
        except ValueError:
            break  # blad sieci albo serwera: nie meczymy go dalej, nastepny cykl sprobuje ponownie
        res["looked_up"] += 1
        if info and apply_lookup(info):
            res["found"] += 1
            writes.extend((d, k) for d in devs if k in d.mc.contacts)
    done = set()
    for d, k in writes:
        if (d.id, k) in done or res["written"] >= 8 + (30 if force else 0):
            continue
        done.add((d.id, k))
        c, row = d.mc.contacts.get(k), db.execute("select lat,lon from nodes where key=?", (k,)).fetchone()
        if not c or not row or not valid_pos(row[0], row[1]) or valid_pos(c.get("adv_lat"), c.get("adv_lon")):
            continue
        if (c.get("flags") or 0) & 1:
            res["fav_skipped"] += 1
            continue
        new = dict(c)
        new.update({"adv_lat": float(row[0]), "adv_lon": float(row[1]), "lastmod": int(time.time())})
        try:
            async with d.lock:
                r = await d.mc.commands.add_contact(new)
        except Exception:
            continue
        if ok_event(r):
            d.mc._contacts[k] = new
            res["written"] += 1
            res["names"].append(c.get("adv_name") or k[:8])
            await asyncio.sleep(1.2)
    db.commit()
    if res["found"] or res["written"]:
        if res["written"] and devs:
            await broadcast({"type": "radio_event", "event": radio_event(devs[0].id, "positions_filled", {"names": res["names"][:8], "count": res["written"]})})
        await broadcast({"type": "positions_filled", "found": res["found"], "written": res["written"]})
    return res


async def position_filler():
    await asyncio.sleep(90)  # po starcie radia maja chwile na odczyt kontaktow
    while True:
        try:
            if CFG.get("auto_position_lookup", True):
                await fill_positions()
        except Exception:
            traceback.print_exc()
        await asyncio.sleep(POS_CYCLE_S)


async def op_positions_fill(body):
    """Uzupelnia teraz brakujace pozycje kontaktow (Litescope + zapis do radia); keys = tylko wskazane kontakty."""
    if IS_REMOTE.get():
        raise ValueError(tr("pobieranie danych z zewnątrz jest niedostępne przy dostępie zdalnym"))
    keys = {str(k).lower() for k in (body.get("keys") or [])}
    return await fill_positions(limit=40, only=keys or None, force=True)


def read_baseline():
    """Wiadomosci z historii sprzed wprowadzenia zapamietywania uznajemy za przeczytane."""
    if not CFG.get("read_baseline"):
        CFG["read_baseline"] = now()
        save_config()
    return CFG["read_baseline"]


async def op_unread(body):
    """Liczba nieprzeczytanych wiadomosci przychodzacych: klucze jak na stronie ('c<id kanalu>' i 'dm:<nasz klucz>:<kontakt>')."""
    base = read_baseline()
    counts, ment = {}, {}
    names = {(d.mc.self_info or {}).get("name") for d in devices.values() if d.mc is not None and getattr(d.mc, "self_info", None)} - {None, ""}
    for ck, text in db.execute("select m.chan_key, m.text from messages m left join read_state r on r.key = 'c' || m.chan_key "
                               "where m.kind='chan' and m.direction='in' and m.chan_key is not null and m.ts > coalesce(r.ts, ?)", (base,)):
        k = "c" + ck
        counts[k] = counts.get(k, 0) + 1
        if names and any(mentions(n, text or "") for n in names):  # wiadomosci skierowane do nas (w kazdym zapisie, jak w testach #bot)
            ment[k] = ment.get(k, 0) + 1
    for me, peer, n in db.execute("select m.me, substr(m.peer,1,12), count(*) from messages m "
                                  "left join read_state r on r.key = 'dm:' || coalesce(m.me,'') || ':' || substr(m.peer,1,12) "
                                  "where m.kind='dm' and m.direction='in' and m.ts > coalesce(r.ts, ?) group by m.me, substr(m.peer,1,12)", (base,)):
        counts["dm:%s:%s" % (me or "", peer)] = n
    return {"counts": counts, "mentions": ment}


async def op_mark_read(body):
    """Oznacza wskazane rozmowy (keys) albo wszystkie nieprzeczytane (all) jako przeczytane, bez ich otwierania."""
    keys = list((await op_unread({}))["counts"]) if body.get("all") else [str(k)[:80] for k in (body.get("keys") or [])][:500]
    t = now()
    for k in keys:
        db.execute("insert into read_state(key, ts) values(?,?) on conflict(key) do update set ts=excluded.ts", (k, t))
    db.commit()
    for k in keys:
        await broadcast({"type": "read", "key": k})
    return {"marked": len(keys)}


async def op_conv_open(body):
    """Otwarcie rozmowy: zwraca moment ostatniego przeczytania (do wyroznienia nowych) i, gdy mark nie jest false, oznacza ja jako przeczytana."""
    key = str(body.get("key") or "")[:80]
    if not key:
        raise ValueError(tr("niepoprawny klucz publiczny"))
    row = db.execute("select ts from read_state where key=?", (key,)).fetchone()
    since = row[0] if row else read_baseline()
    if body.get("mark", True):
        db.execute("insert into read_state(key, ts) values(?,?) on conflict(key) do update set ts=excluded.ts", (key, now()))
        db.commit()
        await broadcast({"type": "read", "key": key})
    return {"since": since}


async def op_coverage(body):
    """Kogo slyszymy bezposrednio, z jakim SNR i ile razy, w oknie czasu (from/to w sekundach epoch albo days). device: id albo 'all'."""
    t1 = float(body.get("to") or now())
    t0 = float(body.get("from") or t1 - float(body.get("days") or 7) * 86400)
    d0, d1 = (time.strftime("%Y-%m-%d", time.localtime(x)) for x in (t0, t1))
    dev = body.get("device")
    one = bool(dev and dev != "all")  # all = tylko nasze radia; repeater odpytywany przez radio jest osobnym zrodlem
    q = ("select key, sum(n), max(snr_max), sum(snr_sum), max(rssi_max), max(last), max(direct) from coverage where day between ? and ?"
         + (" and device=?" if one else " and device not like 'rpt:%'") + " group by key")
    args = [d0, d1] + ([dev] if one else [])
    d = devices.get(dev) if one else next((x for x in devices.values() if x.mc is not None), None)
    ref = (d.home() if d else None) or CFG.get("home")
    origin = None
    if one and str(dev).startswith("rpt:"):  # zasieg repeatera liczymy i rysujemy od jego pozycji, nie od naszej
        rp = db.execute("select name, lat, lon from nodes where key like ?", (dev[4:] + "%",)).fetchone()
        if rp and valid_pos(rp[1], rp[2]):
            ref = origin = {"lat": rp[1], "lon": rp[2], "name": rp[0]}
    out, nopos, skip = [], [], cov_ignored()
    for key, n, smax, ssum, rmax, last, direct in db.execute(q, args):
        if key[:12] in skip:
            continue
        row = db.execute("select name, type, lat, lon, pos_src from nodes where key=?", (key,)).fetchone()
        name, typ, lat, lon, ps = row if row else (None, None, None, None, None)
        item = {"key": key, "name": name or key[:8], "type": typ, "n": n, "snr_best": smax, "snr_avg": round(ssum / n, 1),
                "rssi_best": rmax, "last": last, "direct": bool(direct)}
        if valid_pos(lat, lon):
            item.update(lat=lat, lon=lon, pos_src=ps)
            if ref:
                item["dist"], item["az"] = hav(ref["lat"], ref["lon"], lat, lon)
            out.append(item)
        else:
            nopos.append(item)
    out.sort(key=lambda x: -x["snr_best"])
    ignored = [{"key": k, "name": (db.execute("select name from nodes where key like ?", (k + "%",)).fetchone() or [k])[0]} for k in sorted(skip)]
    sources = []
    for (sd,) in db.execute("select distinct device from coverage order by device"):
        if sd.startswith("rpt:"):
            nm = (db.execute("select name from nodes where key like ?", (sd[4:] + "%",)).fetchone() or [sd[4:]])[0]
            sources.append({"id": sd, "name": nm, "kind": "rpt"})
        elif sd in devices:
            sources.append({"id": sd, "name": devices[sd].name, "kind": "dev"})
    return {"nodes": out, "nopos": nopos, "ref": ref, "mark": CFG.get("coverage_mark"), "from": t0, "to": t1, "ignored": ignored, "sources": sources, "origin": origin}


def parse_rx_info(info):
    """Pola pakietu z dziennika odbioru; wiersze obciete do 600 znakow czytamy po polach."""
    try:
        return json.loads(info)
    except (ValueError, TypeError):
        j = {}
        for k in ("route_typename", "payload_typename", "path", "adv_key"):
            m = re.search(r'"%s": "([^"]*)"' % k, info or "")
            if m:
                j[k] = m.group(1)
        for k in ("path_len", "path_hash_size"):
            m = re.search(r'"%s": (\d+)' % k, info or "")
            if m:
                j[k] = int(m.group(1))
        return j


TOPO_MAX_KM = 150     # skrot trasy dopasowujemy do repeaterow nie dalej niz tyle od domu (floody niosa sie dalej niz bezposredni sasiad)


_hop_res = {"t": 0.0, "fn": None}


def hop_resolver():
    """Funkcja skrot trasy -> klucz repeatera (None, gdy skrot jest niejednoznaczny lub nieznany). Kandydaci sa odswiezani co 5 minut."""
    if _hop_res["fn"] is None or now() - _hop_res["t"] > 300:
        ref = CFG.get("home")
        cands = [k for k, la, lo in cov_candidates() if not ref or hav(ref["lat"], ref["lon"], la, lo)[0] <= TOPO_MAX_KM]
        cache = {}

        def res(h):
            if h not in cache:
                hits = [k for k in cands if k.startswith(h)]
                cache[h] = hits[0] if len(hits) == 1 else None
            return cache[h]

        _hop_res.update(t=now(), fn=res)
    return _hop_res["fn"]


def rx_chain(j, res, own=()):
    """Droga pakietu: [nadawca anonsu] + repeatery z trasy + "me" (nasze radio). Nierozpoznany skrot to None.
    Pusta lista, gdy pakiet nie niesie uzytecznej trasy (np. direct bez sciezki)."""
    path = str(j.get("path") or "").lower()
    adv = str(j.get("adv_key") or "").lower() if j.get("payload_typename") == "ADVERT" else ""
    if adv and adv[:12] in own:
        return []
    if not path:
        return [adv, "me"] if adv and j.get("path_len") == 0 else []  # zero-hop anons: slyszymy nadawce bezposrednio
    if j.get("route_typename") not in ("FLOOD", "TC_FLOOD"):
        return []
    hs = split_path(path, j.get("path_hash_size") or 1)
    if not hs or not all(re.fullmatch(r"[0-9a-f]+", h) for h in hs):
        return []
    return ([adv] if adv else []) + [res(h) for h in hs] + ["me"]


def chain_has_link(ch):
    return any(a and b for a, b in zip(ch, ch[1:]))


async def op_topo_replay(body):
    """Pakiety z dziennika odbioru w oknie czasu jako lancuchy wezlow, do odtwarzania animacji na mapie (przyspieszone).
    Gdy pakietow jest wiecej niz max, bierzemy co k-ty (rozklad w czasie zostaje)."""
    t1 = float(body.get("to") or now())
    t0 = float(body.get("from") or t1 - 3600)
    mx = max(1000, min(int(body.get("max") or 30000), 60000))
    res, own = hop_resolver(), own_identities()
    rows = db.execute("select ts, snr, info from rxlog where ts between ? and ? order by ts", (t0, t1)).fetchall()
    idx, keys, out = {}, [], []
    for n, (ts, snr, info) in enumerate(rows):
        if n % 3000 == 2999:
            await asyncio.sleep(0)
        ch = rx_chain(parse_rx_info(info), res, own)
        if not chain_has_link(ch):
            continue
        out.append([round(ts, 1), [(-1 if k is None else idx.setdefault(k, len(idx))) for k in ch], snr])
    keys = [k for k, _ in sorted(idx.items(), key=lambda x: x[1])]
    total = len(out)
    if total > mx:
        step = -(-total // mx)
        out = out[::step]
    return {"keys": keys, "pk": out, "from": t0, "to": t1, "total": total, "sampled": total > mx}


async def op_topology(body):
    """Kto kogo slyszy: krawedzie z tras pakietow w dzienniku odbioru (kolejni repeatery na trasie, ostatni z nich i my, nadawca anonsu
    i pierwszy repeater) oraz z list sasiadow odpytywanych repeaterow. Skrot trasy bez jednoznacznego repeatera przerywa lancuch
    (nie zgadujemy). Dla kazdego repeatera liczymy tez, ile wezlow odpadloby od nas, gdyby go zabraklo."""
    days = max(0.02, min(float(body.get("days") or 7), 365))
    min_n = max(1, int(body.get("min_n") or 2))
    t0 = now() - days * 86400
    ref, own, res = CFG.get("home"), own_identities(), hop_resolver()
    edges, through, paths = {}, {}, 0

    def edge(a, b, snr=None, n=1, snr_sum=None):
        if not a or not b or a == b:
            return
        e = edges.setdefault((min(a, b), max(a, b)), [0, 0.0, 0])
        e[0] += n
        if snr_sum is not None:
            e[1] += snr_sum
            e[2] += n
        elif snr is not None:
            e[1] += snr
            e[2] += 1

    i = 0
    for ts, snr, info in db.execute("select ts, snr, info from rxlog where ts>?", (t0,)).fetchall():
        i += 1
        if i % 3000 == 0:
            await asyncio.sleep(0)
        j = parse_rx_info(info)
        ch = rx_chain(j, res, own)
        if not ch:
            continue
        if len(ch) == 2:  # zero-hop anons: slyszymy nadawce bezposrednio
            edge(ch[0], "me", snr)
            continue
        paths += 1
        hops = ch[1:-1] if (j.get("payload_typename") == "ADVERT" and j.get("adv_key")) else ch[:-1]  # bez nadawcy anonsu i bez "me"
        for k in set(x for x in hops if x):
            through[k] = through.get(k, 0) + 1
        for a, b in zip(ch, ch[1:]):
            edge(a, b, snr if b == "me" else None)
    d0 = time.strftime("%Y-%m-%d", time.localtime(t0))
    for dev, key, n, ssum in db.execute("select device, key, sum(n), sum(snr_sum) from coverage where day>=? and device like 'rpt:%' group by device, key", (d0,)).fetchall():
        rk = db.execute("select key from nodes where key like ?", (dev[4:] + "%",)).fetchone()
        if rk:
            edge(key, rk[0], n=n, snr_sum=ssum)
    edges = {k: v for k, v in edges.items() if v[0] >= min_n}
    adj = {}
    for (a, b) in edges:
        adj.setdefault(a, set()).add(b)
        adj.setdefault(b, set()).add(a)

    def reach(skip=None):
        seen, todo = {"me"}, ["me"]
        while todo:
            for y in adj.get(todo.pop(), ()):
                if y != skip and y not in seen:
                    seen.add(y)
                    todo.append(y)
        return seen

    base = reach()
    nodes = []
    for k in adj:
        if k == "me":
            nodes.append({"key": "me", "name": tr("Ja (moje radia)"), "type": 0, "lat": (ref or {}).get("lat"), "lon": (ref or {}).get("lon"), "through": 0, "cut": 0, "deg": len(adj[k])})
            continue
        r = db.execute("select name, type, lat, lon from nodes where key=?", (k,)).fetchone()
        name, typ, lat, lon = r if r else (None, None, None, None)
        nd = {"key": k, "name": name or k[:8], "type": typ, "through": through.get(k, 0), "deg": len(adj[k]), "cut": 0}
        if valid_pos(lat, lon):
            nd.update(lat=lat, lon=lon)
        if typ in (2, 3) and k in base:
            nd["cut"] = len(base) - len(reach(k)) - 1  # ile wezlow (bez niego samego) przestaje byc osiagalnych od nas
        nodes.append(nd)
    return {"nodes": nodes, "paths": paths, "days": days, "min_n": min_n, "ref": ref,
            "edges": [{"a": a, "b": b, "n": v[0], "snr": round(v[1] / v[2], 1) if v[2] else None} for (a, b), v in edges.items()]}


async def op_coverage_exclude(body):
    """Wezel, ktorego nie chcemy w zasiegu (np. radio, ktore stalo przy komputerze): znika ze statystyk i nie jest dalej liczony.
    Wykluczenie kasuje jego dotychczasowe statystyki; przywrocenie (on=false) zaczyna liczyc od nowa."""
    k = str(body.get("key") or "").lower()[:12]
    if not re.fullmatch(r"[0-9a-f]{12}", k):
        raise ValueError(tr("niepoprawny klucz publiczny"))
    lst = cov_ignored()
    removed = 0
    if body.get("on", True):
        lst.add(k)
        removed = db.execute("delete from coverage where key like ?", (k + "%",)).rowcount
        db.commit()
    else:
        lst.discard(k)
    CFG["coverage_ignore"] = sorted(lst)
    save_config()
    return {"ignored": CFG["coverage_ignore"], "removed": removed}


async def op_coverage_mark_set(body):
    """Znacznik zmiany (np. nowa antena): porownujemy okresy przed nim i po nim. on=false kasuje."""
    CFG["coverage_mark"] = now() if body.get("on", True) else None
    save_config()
    return CFG["coverage_mark"]


async def op_watch_set(body):
    """Pilnowany kontakt: jego wiadomosci prywatne strona pokazuje w okienku. Zapis tylko w programie, nie w radiu."""
    peer = str(body.get("peer") or "")[:12].lower()
    if not re.fullmatch(r"[0-9a-f]{12}", peer):
        raise ValueError(tr("niepoprawny klucz publiczny"))
    lst = set(CFG.get("watched") or [])
    if body.get("on"):
        lst.add(peer)
    else:
        lst.discard(peer)
    CFG["watched"] = sorted(lst)
    save_config()
    await broadcast({"type": "watched", "list": CFG["watched"]})
    return CFG["watched"]


async def op_lookup_setting(body):
    if IS_REMOTE.get():
        raise ValueError(tr("zmiana ustawień jest niedostępna przy dostępie zdalnym"))
    CFG["auto_position_lookup"] = bool(body.get("enabled"))
    save_config()
    return {"enabled": CFG["auto_position_lookup"]}


async def op_node_lookup(body):
    """Pobiera z Litescope brakujace dane wezlow (pozycja, nazwa, typ) i wpisuje je do bazy; tylko na zadanie, do 40 kluczy naraz."""
    if IS_REMOTE.get():
        raise ValueError(tr("pobieranie danych z zewnątrz jest niedostępne przy dostępie zdalnym"))
    keys = [str(k).lower() for k in (body.get("keys") or [body.get("key")]) if k][:40]
    out = []
    for k in keys:
        try:
            info = await litescope_lookup(k)
        except ValueError as e:
            out.append({"key": k, "error": str(e)})
            if "Litescope" in str(e):  # blad serwera lub sieci: nie meczymy go kolejnymi zapytaniami
                break
            continue
        if info is None:
            out.append({"key": k, "found": False})
            continue
        got = apply_lookup(info)
        out.append({"key": k, "found": True, "name": info.get("name"), "has_position": info["has_position"], "position_added": got})
    return {"results": out, "added": sum(1 for r in out if r.get("position_added"))}


async def op_node_forget(body):
    d = dev_of(body)
    key = str(body["key"]).lower()
    if key in d.mc.contacts:
        raise ValueError(tr("kontakt jest w radiu: najpierw usuń go z radia"))
    db.execute("delete from nodes where key=?", (key,))
    db.commit()
    return True


async def op_contact_readd(body):
    """Dopisuje do radia kontakt znany z pamieci programu (np. nadpisany w radiu); stara trasa jest kasowana (flood)."""
    d = dev_of(body)
    key = str(body["key"]).lower()
    row = db.execute("select name,type,lat,lon,adv_ts,flags from nodes where key=?", (key,)).fetchone()
    if key in d.mc.contacts:
        c = dict(d.mc.contacts[key])
    elif row:
        c = {"public_key": key, "adv_name": row[0] or key[:8], "type": row[1] or 1, "adv_lat": row[2] or 0.0, "adv_lon": row[3] or 0.0,
             "last_advert": int(row[4] or time.time()), "flags": int(row[5] or 0)}
    else:
        raise ValueError(tr("nie ma takiego kontaktu"))
    if row and not valid_pos(c.get("adv_lat"), c.get("adv_lon")) and valid_pos(row[2], row[3]):
        c["adv_lat"], c["adv_lon"] = float(row[2]), float(row[3])  # radio nie ma pozycji, a baza ma (np. z anonsu albo Litescope)
    if body.get("keep_path") and key in d.mc.contacts:
        c["lastmod"] = int(time.time())
    else:
        c.update({"out_path_len": -1, "out_path": "", "out_path_hash_mode": 0, "lastmod": int(time.time())})
    c.setdefault("flags", 0)
    victim = None
    if key not in d.mc.contacts and len(d.mc.contacts) >= d.max_contacts:  # pelna tabela: trzeba zwolnic miejsce
        olds = sorted((v for k, v in d.mc.contacts.items() if not (v.get("flags") or 0) & 1), key=lambda v: v.get("last_advert") or 0)
        if not olds:
            raise ValueError(tr("tabela radia jest pełna i wszystkie kontakty są ulubione"))
        victim = olds[0]
        if not body.get("make_room"):
            return {"needs_room": {"name": victim.get("adv_name"), "key": victim["public_key"]}}
    async with d.lock:
        if victim:
            await d.mc.commands.remove_contact(victim)
            d.expected_gone.add(victim["public_key"][:12])
            d.mc._contacts.pop(victim["public_key"], None)
        r = await d.mc.commands.add_contact(c)
        ok = ok_event(r)
        verified = None
        if ok:  # czy radio faktycznie trzyma kontakt: odczyt z powrotem (komenda moze przejsc, a wpis nie zostac)
            try:
                v = await d.mc.commands.get_contact_by_key(bytes.fromhex(key))
                verified = v is not None and v.type != EventType.ERROR
            except Exception:
                verified = None
    if not ok:
        raise ValueError(tr("urządzenie odrzuciło kontakt: {why} (lista pełna albo niepoprawna karta?)", why=r.type))
    d.mc._contacts[key] = c
    await broadcast({"type": "radio_event", "event": radio_event(d.id, "restored", {"name": c.get("adv_name"), "key": key[:12], "verified": verified})})
    return {"ok": True, "name": c.get("adv_name"), "removed": victim.get("adv_name") if victim else None, "verified": verified}


async def op_contact_share_radio(body):
    """Wysyla kontakt radiem (zero-hop) do sasiadow."""
    d = dev_of(body)
    c = d.contact(body["key"])
    async with d.lock:
        r = await d.mc.commands.share_contact(c)
    if not ok_event(r):
        raise ValueError(tr("błąd: {why}", why=r.type))
    return {"sent_at": now()}


async def op_pending_list(body):
    d = dev_of(body)
    h = d.home()
    out = []
    for pk, c in list(d.mc.pending_contacts.items()):
        lat, lon = c.get("adv_lat") or 0, c.get("adv_lon") or 0
        dist = hav(h["lat"], h["lon"], lat, lon)[0] if h and (lat or lon) else None
        out.append({"key": pk, "name": c.get("adv_name"), "type": c.get("type"), "dist": dist})
    return out


async def op_pending_add(body):
    d = dev_of(body)
    c = d.mc.pending_contacts.get(body["key"])
    if c is None:
        raise ValueError(tr("kontakt już nie jest oczekujący"))
    async with d.lock:
        r = await d.mc.commands.add_contact(c)
        if ok_event(r):
            d.mc.pop_pending_contact(body["key"])
            await d.mc.ensure_contacts(follow=True)
    if not ok_event(r):
        raise ValueError(tr("błąd: {why}", why=r.type))
    return True


# ---------------------------------------------------------------- API: konfiguracja urzadzenia
def g(r):
    return getattr(r, "payload", r)


async def read_channels(mc, limit):
    """Kanaly z radia: do jego limitu (zwykle 40 miejsc), konczymy po kilku pustych z rzedu albo po bledzie odczytu."""
    out, empty, bad = [], 0, 0
    for i in range(max(8, int(limit or 8))):
        p, ended = None, False
        for attempt in range(4):  # odpowiedz niesie numer kanalu: spozniona odpowiedz na poprzednie pytanie nie moze trafic pod zly numer
            r = await mc.commands.get_channel(i)
            if r is None:  # brak odpowiedzi (slabe lacze BLE): ponawiamy, a nie uznajemy tego za koniec listy
                await asyncio.sleep(0.4)
                continue
            if r.type == EventType.ERROR:  # tylko jednoznaczny blad od radia konczy liste
                ended = True
                break
            if (r.payload or {}).get("channel_idx", i) == i:
                p = r.payload or {}
                break
        if ended:
            break
        if p is None:  # kilka razy brak/zla odpowiedz: miejsce zostaje nieustalone (puste, oznaczone), a odczyt nie zgaduje i idzie dalej
            out.append({"idx": i, "name": "", "secret": "", "unreliable": True})
            bad += 1
            if bad >= 3:  # lacze praktycznie nie dziala: nie ciagniemy odczytu do konca tablicy
                break
            continue
        bad = 0
        sec = p.get("channel_secret")
        if isinstance(sec, (bytes, bytearray)):
            sec = sec.hex()
        name = str(p.get("channel_name") or "")
        out.append({"idx": i, "name": name, "secret": sec or ""})
        empty = 0 if name else empty + 1
        if i >= 7 and empty >= 4:
            break
    return out


def bot_index(d):
    for i, n in enumerate(d.chan_names):
        if str(n).lower() == "#bot":
            return i
    return None


def bot_channel_for(d):
    """Kanal testowy: ten o nazwie #bot z radia, gdziekolwiek stoi. Numer z konfiguracji tylko wtedy, gdy lista kanalow radia
    nie jest jeszcze wczytana; przy wczytanej liscie bez #bot odmawiamy, zeby nie nadac na przypadkowy kanal."""
    i = bot_index(d)
    if i is not None:
        return i
    if not any(d.chan_names):
        return CFG["bot_channel"]
    raise ValueError(tr("w radiu {name} nie ma kanału #bot; dodaj go w zakładce Urządzenia → Kanały", name=d.name))


async def read_config(d, with_secrets=False):
    c = d.mc.commands
    out = {}
    si = dict(d.mc.self_info)
    pub = si.pop("public_key", "")
    out["pubkey"] = pub if with_secrets else pub[:16]
    out["self"] = si
    try:
        out["device_info"] = g(await c.send_device_query())
    except Exception:
        out["device_info"] = {}
    for k, f in (("autoadd", c.get_autoadd_config), ("scope", c.get_default_flood_scope),
                 ("path_hash_mode", c.get_path_hash_mode), ("custom_vars", c.get_custom_vars)):
        try:
            out[k] = g(await f())
        except Exception:
            out[k] = None
    try:
        chans = await read_channels(d.mc, d.max_channels)
    except Exception:
        chans = []
    while len(chans) < 8:
        chans.append({"idx": len(chans), "name": "", "secret": ""})
    out["channels"] = chans
    return out


async def op_settings_get(body):
    d = dev_of(body)
    async with d.lock:
        out = await read_config(d)
    for ch in out["channels"]:
        ch["hashtag_ok"] = bool(ch["name"].startswith("#") and ch["secret"] and
                                hashlib.sha256(ch["name"].encode()).digest()[:16].hex() == ch["secret"])
        ch["secret"] = (ch["secret"][:6] + "…") if ch["secret"] else ""
    return out


async def op_settings_set(body):
    d = dev_of(body)
    c = d.mc.commands
    s = body["settings"]
    done, failed = [], []

    async def run(key, coro):
        try:
            r = await coro
            (done if ok_event(r) else failed).append(key)
        except Exception as e:
            failed.append(f"{key}: {e}")

    async with d.lock:
        si = d.mc.self_info
        if "name" in s:
            await run("name", c.set_name(s["name"]))
        if "radio" in s:
            f, bw, sf, cr = s["radio"]
            await run("radio", c.set_radio(float(f), float(bw), int(sf), int(cr)))
        if "tx" in s:
            await run("tx", c.set_tx_power(int(s["tx"])))
        if "autoadd" in s:
            await run("autoadd", c.set_autoadd_config(int(s["autoadd"])))
        if "scope" in s:
            await run("scope", c.set_default_flood_scope(s["scope"]))
        if "path_hash_mode" in s:
            await run("path_hash_mode", c.set_path_hash_mode(int(s["path_hash_mode"])))
        if "coords" in s:
            await run("coords", c.set_coords(float(s["coords"][0]), float(s["coords"][1])))
        if any(k in s for k in ("manual_add", "multi_acks", "adv_loc_policy", "telemetry")):
            await run("params", c.set_other_params(
                bool(s.get("manual_add", si.get("manual_add_contacts", False))),
                int(si.get("telemetry_mode_base", 0)), int(si.get("telemetry_mode_loc", 0)),
                int(si.get("telemetry_mode_env", 0)),
                int(s.get("adv_loc_policy", si.get("adv_loc_policy", 0)))))
        if "multi_acks" in s:
            await run("multi_acks", c.set_multi_acks(int(s["multi_acks"])))
        for k, v in (s.get("custom_vars") or {}).items():
            await run("var:" + k, c.set_custom_var(k, str(v)))
        if s.get("sync_time"):
            # firmware nie pozwala cofnac zegara: gdy urzadzenie spieszy sie o chwile, nie ma czego ustawiac
            try:
                drift = int((await c.get_time()).payload["time"]) - time.time()
            except Exception:
                drift = None
            if drift is not None and -2 <= drift <= 60:  # roznica ponizej 2 s = zegar jest dobry
                done.append("time")
            elif drift is not None and drift > 60:
                failed.append("time: " + tr("zegar urządzenia spieszy się o {s} s, a firmware nie pozwala go cofnąć (pomaga restart urządzenia i ponowna synchronizacja)", s=int(drift)))
            else:
                await run("time", c.set_time(int(time.time())))
        try:
            r = await c.send_appstart()
        except Exception:
            pass
    try:
        await d.snapshot(record_only=True)  # nowy punkt odniesienia: zmiana zrobiona tutaj nie jest "zmiana poza programem"
    except Exception:
        pass
    return {"applied": done, "failed": failed}


async def op_channel_set(body):
    d = dev_of(body)
    idx, name = int(body["idx"]), (body.get("name") or "").strip()
    key = (body.get("key") or "").strip().lower()
    secret = b""
    async with d.lock:
        before = await d.mc.commands.get_channel(idx)  # co bylo w tym miejscu (usuniete znika tez z pozostalych radiow)
        bp = (before.payload or {}) if before is not None and before.type != EventType.ERROR else {}
        old = bp.get("channel_secret")
        old = old.hex() if isinstance(old, (bytes, bytearray)) else str(old or "")
        old_name = str(bp.get("channel_name") or "")
        if not name:
            r = await d.mc.commands.set_channel(idx, "", bytes(16))
        else:
            if key:
                secret = bytes.fromhex(key)
                if len(secret) != 16:
                    raise ValueError(tr("klucz musi mieć 32 znaki hex (16 B)"))
            elif name.startswith("#"):
                secret = hashlib.sha256(name.encode()).digest()[:16]
            else:
                raise ValueError(tr("kanał bez # wymaga klucza hex (32 znaki)"))
            r = await d.mc.commands.set_channel(idx, name, secret)
    if ok_event(r):
        gone = old_name and old.lower() != secret.hex()
        if idx < len(d.chan_names) and d.chan_names[idx] and (not name or gone):
            d.expected_chan_gone.add(d.chan_names[idx])  # usuniecie na polecenie uzytkownika nie jest "zniknieciem"
        set_slot(d, idx, name, secret.hex())
        me = identity_of(d.id)
        if gone:
            share_channel(me, old, old_name, removed=1)
        if name:
            channel_upsert(secret.hex(), name)
            db.commit()
            share_channel(me, secret.hex(), name)
        await d.push_status()
        if me:
            await sync_peers(me, d.id)
    return {"ok": ok_event(r)}


async def op_channel_add(body):
    """Dodaje kanal w pierwszym wolnym miejscu radia. Nazwa z # = klucz z nazwy; inne nazwy wymagaja klucza hex."""
    d = dev_of(body)
    name, key = (body.get("name") or "").strip(), (body.get("key") or "").strip().lower()
    if not name:
        raise ValueError(tr("wpisz nazwę kanału"))
    if key:
        try:
            secret = bytes.fromhex(key)
        except ValueError:
            secret = b""
        if len(secret) != 16:
            raise ValueError(tr("klucz musi mieć 32 znaki hex (16 B)"))
    elif name.startswith("#"):
        secret = hashlib.sha256(name.encode()).digest()[:16]
    else:
        raise ValueError(tr("kanał bez # wymaga klucza hex (32 znaki)"))
    async with d.lock:
        chans = await read_channels(d.mc, d.max_channels)
        if any(c["secret"] == secret.hex() and c["name"] for c in chans):
            raise ValueError(tr("ten kanał jest już w radiu"))
        if any(c.get("unreliable") for c in chans):  # nie ryzykujemy nadpisania zajetego miejsca, ktorego nie udalo sie odczytac
            raise ValueError(tr("odczyt kanałów z radia jest niepewny (słabe łącze); spróbuj ponownie"))
        free = next((c["idx"] for c in chans if not c["name"]), len(chans) if len(chans) < d.max_channels else None)
        if free is None:
            raise ValueError(tr("w radiu nie ma wolnego miejsca na kanał"))
        r = await d.mc.commands.set_channel(free, name, secret)
    if not ok_event(r):
        raise ValueError(tr("błąd: {why}", why=r.type))
    set_slot(d, free, name, secret.hex())
    channel_upsert(secret.hex(), name)
    db.commit()
    me = identity_of(d.id)
    share_channel(me, secret.hex(), name)
    await d.push_status()
    if me:
        await sync_peers(me, d.id)
    return {"ok": True, "name": name, "slot": free}


async def op_channels_known(body):
    """Kanaly znane programowi (ze wszystkich radi) z informacja, czy sa w tym radiu."""
    d = dev_of(body)
    onradio = {c["secret"]: c["idx"] for c in await read_channels(d.mc, d.max_channels) if c["name"] and c["secret"]}
    return [{"secret": s, "name": n, "slot": onradio.get(s), "on_radio": s in onradio}
            for s, n in db.execute("select secret, name from channels order by name")]


async def op_channel_restore(body):
    """Dopisuje do radia kanal znany programowi, w pierwszym wolnym miejscu."""
    d = dev_of(body)
    secret = str(body["secret"]).lower()
    row = db.execute("select name from channels where secret=?", (secret,)).fetchone()
    if not row:
        raise ValueError(tr("nie ma takiego kanału"))
    chans = await read_channels(d.mc, d.max_channels)
    if any(c["secret"] == secret for c in chans):
        raise ValueError(tr("ten kanał jest już w radiu"))
    free = next((c["idx"] for c in chans if not c["name"]), len(chans) if len(chans) < d.max_channels else None)
    if free is None:
        raise ValueError(tr("w radiu nie ma wolnego miejsca na kanał"))
    async with d.lock:
        r = await d.mc.commands.set_channel(free, row[0], bytes.fromhex(secret))
    if not ok_event(r):
        raise ValueError(tr("błąd: {why}", why=r.type))
    set_slot(d, free, row[0], secret)
    me = identity_of(d.id)
    share_channel(me, secret, row[0])
    await d.push_status()
    if me:
        await sync_peers(me, d.id)
    return {"ok": True, "name": row[0], "slot": free}


async def op_channels_copy(body):
    src, dst = devices[body["from"]], devices[body["to"]]
    if not (src.connected() and dst.connected()):
        raise ValueError(tr("oba urządzenia muszą być połączone"))
    n = 0
    for ch in await read_channels(src.mc, src.max_channels):
        sec = bytes.fromhex(ch["secret"]) if ch["secret"] else b""
        if ch["name"] and sec and any(sec):
            async with dst.lock:
                rr = await dst.mc.commands.set_channel(ch["idx"], ch["name"], sec)
            n += ok_event(rr)
    return {"copied": n}


# ---------------------------------------------------------------- API: kopie zapasowe
def safe_name(s):
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", s)[:60]


async def op_backup_create(body):
    inc_key = bool(body.get("include_key"))
    if inc_key and IS_REMOTE.get():
        raise ValueError(tr("kopia z kluczem prywatnym jest niedostępna przy dostępie zdalnym"))
    d = dev_of(body)
    async with d.lock:
        cfg = await read_config(d, with_secrets=True)
        key = None
        if inc_key:
            r = await d.mc.commands.export_private_key()
            if r.type == EventType.PRIVATE_KEY:
                key = r.payload["private_key"]
                key = key.hex() if isinstance(key, (bytes, bytearray)) else key
        await d.mc.ensure_contacts(follow=True)
        contacts = [dict(c) for c in d.mc.contacts.values()]
    data = {"version": 1, "created": time.strftime("%Y-%m-%d %H:%M:%S"), "device": d.name,
            "address": d.addr, "config": cfg, "contacts": contacts, "private_key": key}
    fn = f"{safe_name(d.id)}_{time.strftime('%Y%m%d_%H%M%S')}{'_KEY' if key else ''}.json"
    with open(os.path.join(BACKUPS, fn), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1, default=str)
    return {"file": fn, "contacts": len(contacts), "channels": len([c for c in cfg["channels"] if c["name"]]),
            "has_key": bool(key)}


async def op_backup_list(body):
    out = []
    for fn in sorted(os.listdir(BACKUPS), reverse=True):
        if not fn.endswith(".json"):
            continue
        p = os.path.join(BACKUPS, fn)
        try:
            with open(p, encoding="utf-8") as f:
                j = json.load(f)
            out.append({"file": fn, "created": j.get("created"), "device": j.get("device"),
                        "kind": j.get("kind", "companion"),
                        "contacts": len(j.get("contacts", [])), "has_key": bool(j.get("private_key")),
                        "size": os.path.getsize(p)})
        except Exception:
            continue
    return out


def backup_path(fn):
    fn = os.path.basename(fn)
    p = os.path.join(BACKUPS, fn)
    if not os.path.exists(p):
        raise ValueError(tr("brak takiej kopii"))
    return p


async def op_backup_delete(body):
    os.remove(backup_path(body["file"]))
    return True


async def op_backup_restore(body):
    d = dev_of(body)
    with open(backup_path(body["file"]), encoding="utf-8") as f:
        j = json.load(f)
    what = body.get("what", {})
    c = d.mc.commands
    log = []
    async with d.lock:
        cfg = j["config"]
        si = cfg.get("self", {})
        if what.get("settings"):
            for key, coro in (
                ("name", c.set_name(si["name"]) if si.get("name") else None),
                ("radio", c.set_radio(si["radio_freq"], si["radio_bw"], si["radio_sf"], si["radio_cr"]) if si.get("radio_freq") else None),
                ("tx", c.set_tx_power(si["tx_power"]) if si.get("tx_power") else None),
                ("coords", c.set_coords(si["adv_lat"], si["adv_lon"]) if si.get("adv_lat") is not None else None),
                ("autoadd", c.set_autoadd_config(int(cfg["autoadd"]["config"])) if cfg.get("autoadd") else None),
                ("scope", c.set_default_flood_scope(cfg["scope"]["scope_name"]) if cfg.get("scope") and cfg["scope"].get("scope_name") else None),
                ("path_hash_mode", c.set_path_hash_mode(int(cfg["path_hash_mode"])) if cfg.get("path_hash_mode") is not None else None),
                ("params", c.set_other_params(bool(si.get("manual_add_contacts", False)), int(si.get("telemetry_mode_base", 0)),
                                              int(si.get("telemetry_mode_loc", 0)), int(si.get("telemetry_mode_env", 0)),
                                              int(si.get("adv_loc_policy", 0)))),
            ):
                if coro is None:
                    continue
                try:
                    r = await coro
                    log.append(f"{key}: {r.type.name}")
                except Exception as e:
                    log.append(f"{key}: " + tr("błąd: {why}", why=e))
            for k, v in ((cfg.get("custom_vars") or {}).items()):
                try:
                    r = await c.set_custom_var(k, str(v))
                    log.append(f"var {k}: {r.type.name}")
                except Exception as e:
                    log.append(f"var {k}: " + tr("błąd: {why}", why=e))
        if what.get("channels"):
            for ch in cfg.get("channels", []):
                if ch.get("name") and ch.get("secret"):
                    r = await c.set_channel(ch["idx"], ch["name"], bytes.fromhex(ch["secret"]))
                    log.append(tr("kanał {idx} {name}: {result}", idx=ch["idx"], name=ch["name"], result=r.type.name))
        if what.get("contacts"):
            n = 0
            for ct in j.get("contacts", []):
                if what.get("only_fav") and not ((ct.get("flags") or 0) & 1):
                    continue
                ct = dict(ct)
                ct["out_path_len"] = -1
                ct["out_path"] = ""
                ct.setdefault("out_path_hash_mode", 0)
                r = await c.add_contact(ct)
                n += ok_event(r)
                await asyncio.sleep(1.2)
            log.append(tr("kontakty: {n}", n=n))
        if what.get("key") and j.get("private_key"):
            pk = j["private_key"]
            r = await c.import_private_key(bytes.fromhex(pk) if isinstance(pk, str) else pk)  # kopia trzyma klucz jako hex
            log.append(tr("klucz prywatny: {result} (po restarcie urządzenia)", result=r.type.name))
            await c.reboot()
    return {"log": log}


# ---------------------------------------------------------------- API: repeatery
def find_rpt(d, key=None):
    if key:
        c = d.contact(key)
    else:
        name = CFG["rpt_name"]
        c = next((x for x in d.mc.contacts.values() if x.get("adv_name") == name), None)
        if c is None:
            raise ValueError(tr("brak kontaktu repeatera '{name}'", name=name))
    return c


async def op_rpt_list(body):
    d = dev_of(body)
    out = [x for x in d.contacts() if x["type"] in (2, 3)]
    out.sort(key=lambda x: (x["dist"] is None, x["dist"] or 0))
    polls = {p["key"][:12]: p["every_min"] for p in CFG["rpt_poll"]}  # zbieranie dotyczy repeatera, nie radia
    for x in out:
        x["poll_min"] = polls.get(x["key"][:12], 0)
    return out


async def op_rpt_status(body):
    d = dev_of(body, tx=True)
    c = find_rpt(d, body.get("key"))
    r = None
    for _ in range(3):  # pakiety radiowe sie gubia: do 3 prob po 20 s
        async with d.lock:
            r = await d.mc.commands.req_status_sync(c, timeout=20)
        if r:
            break
    if not r:
        raise ValueError(tr("brak odpowiedzi repeatera po 3 próbach (nie zalogowany / za słaby zasięg?)"))
    RPT_LAST[c["public_key"][:8]] = {"ts": now(), "data": dict(r)}
    db.execute("insert into samples values(?,?,?,?,?,?,?,?,?)",
               (now(), "rpt:" + c["public_key"][:8], r.get("noise_floor"), r.get("last_rssi"), r.get("last_snr"),
                r.get("nb_recv"), r.get("recv_errors"), r.get("nb_sent"), r.get("bat")))
    db.commit()
    return r


RPT_LAST = {}  # klucz[:8] -> ostatni pelny status repeatera (z klikniecia albo z cyklicznego zbierania)
RPT_NB = {}    # klucz[:8] -> ostatnia lista sasiadow


def rpt_neighbour_info(rpt, n):
    """Nazwy i odleglosc sasiada od repeatera (odleglosc tylko gdy prefiks wskazuje dokladnie jeden wezel z pozycja)."""
    pre = str(n.get("pubkey", ""))[:8].lower()
    n["names"] = resolve_hash(pre) if pre else []
    n["dist"] = None
    rows = db.execute("select lat,lon,name from nodes where key like ?", (pre + "%",)).fetchall() if len(pre) >= 6 else []
    if len(rows) != 1:
        return
    lat, lon, name = rows[0]
    if name and not n["names"]:
        n["names"] = [name]
    if valid_pos(lat, lon) and valid_pos(rpt.get("adv_lat"), rpt.get("adv_lon")):
        n["dist"] = hav(rpt["adv_lat"], rpt["adv_lon"], lat, lon)[0]


async def op_rpt_summary(body):
    """To, co program juz wie o repeaterze: ostatnie probki i ostatnie odpowiedzi. Niczego nie wysyla przez radio."""
    d = dev_of(body)
    c = find_rpt(d, body.get("key"))
    k8 = c["public_key"][:8]
    rows = db.execute("select ts,noise,rssi,snr,recv,errors,sent,bat from samples where device=? and ts>? order by ts",
                      ("rpt:" + k8, now() - 86400)).fetchall()
    if not rows:
        rows = db.execute("select ts,noise,rssi,snr,recv,errors,sent,bat from samples where device=? order by ts desc limit 1",
                          ("rpt:" + k8,)).fetchall()
    cols = ["ts", "noise", "rssi", "snr", "recv", "errors", "sent", "bat"]
    return {"rows": [dict(zip(cols, r)) for r in rows], "status": RPT_LAST.get(k8), "neighbours": RPT_NB.get(k8), "now": now()}


async def op_rpt_neighbours(body):
    d = dev_of(body)
    c = find_rpt(d, body.get("key"))
    r = None
    for _ in range(3):
        async with d.lock:
            r = await d.mc.commands.req_neighbours_sync(c, timeout=20)
        if r is not None:
            break
    if r is None:
        raise ValueError(tr("brak odpowiedzi repeatera po 3 próbach"))
    for n in r.get("neighbours", []) if isinstance(r, dict) else []:
        rpt_neighbour_info(c, n)
    RPT_NB[c["public_key"][:8]] = {"ts": now(), "list": r.get("neighbours", []) if isinstance(r, dict) else []}
    try:
        record_rpt_neighbours(d.id, c["public_key"], r)
    except Exception:
        pass
    return r


async def op_rpt_login(body):
    d = dev_of(body, tx=True)
    c = find_rpt(d, body.get("key"))
    async with d.lock:
        r = await d.mc.commands.send_login_sync(c, body["password"], timeout=30)
    if r is None or r.type != EventType.LOGIN_SUCCESS:
        raise ValueError(tr("logowanie nieudane lub brak odpowiedzi"))
    return {"ok": True}


async def rpt_cmd(d, c, cmd, wait=20):
    async with d.lock:
        got = asyncio.get_running_loop().create_future()
        pre = c["public_key"][:12]

        def on_reply(ev):
            # repeater odpowiada zwykla wiadomoscia (txt_type 1), nie pakietem CLI_REPLY
            p = ev.payload or {}
            if str(p.get("pubkey_prefix", "")) == pre and p.get("txt_type", 1) == 1 and not got.done():
                got.set_result(str(p.get("text", "")))

        sub = d.mc.subscribe(EventType.CONTACT_MSG_RECV, on_reply)  # przed wyslaniem, zeby nie zgubic odpowiedzi
        try:
            r = await d.mc.commands.send_cmd(c, cmd)
            if not ok_event(r):
                raise ValueError(tr("błąd: {why}", why=r.type))
            return (await asyncio.wait_for(got, wait)).removeprefix("> ").strip()
        except asyncio.TimeoutError:
            return None
        finally:
            sub.unsubscribe()


async def op_rpt_cmd(body):
    d = dev_of(body, tx=True)
    c = find_rpt(d, body.get("key"))
    return {"sent": True, "reply": await rpt_cmd(d, c, body["cmd"])}


RPT_GETS = ["name", "radio", "tx", "lat", "lon", "repeat", "af", "txdelay", "direct.txdelay", "rxdelay",
            "int.thresh", "multi.acks", "flood.max", "advert.interval", "flood.advert.interval",
            "path.hash.mode", "loop.detect"]


async def op_rpt_config_read(body):
    d = dev_of(body)
    c = find_rpt(d, body.get("key"))
    vals = {}
    for k in RPT_GETS:
        try:
            vals[k] = await rpt_cmd(d, c, f"get {k}", wait=12)
            if vals[k] is None:  # odpowiedz zgubiona w eterze: jedna powtorka
                vals[k] = await rpt_cmd(d, c, f"get {k}", wait=12)
        except Exception as e:
            vals[k] = tr("błąd: {why}", why=e)
        if body.get("progress"):
            await broadcast({"type": "rpt_progress", "key": k})
    data = {"version": 1, "kind": "repeater", "created": time.strftime("%Y-%m-%d %H:%M:%S"),
            "device": c.get("adv_name"), "pubkey": c.get("public_key"), "values": vals, "contacts": []}
    fn = f"rpt_{safe_name(c.get('adv_name') or 'rpt')}_{time.strftime('%Y%m%d_%H%M%S')}.json"
    with open(os.path.join(BACKUPS, fn), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    return {"values": vals, "file": fn}


async def op_rpt_poll_set(body):
    d = dev_of(body)
    c = find_rpt(d, body.get("key"))
    k = c["public_key"]
    CFG["rpt_poll"] = [p for p in CFG["rpt_poll"] if p["key"] != k]
    if int(body.get("every_min", 0)) > 0:
        CFG["rpt_poll"].append({"device": d.id, "key": k, "every_min": int(body["every_min"]), "last": 0})
    save_config()
    return True


# ---------------------------------------------------------------- API: ping, trasy
async def op_ping(body):
    d = dev_of(body, tx=True)
    c = d.contact(body["key"])
    n = max(1, min(int(body.get("count", 3)), 5))
    is_rpt = c.get("type") in (2, 3)
    res = []
    for i in range(n):
        t0 = time.time()
        try:
            async with d.lock:
                if is_rpt:
                    r = await d.mc.commands.req_status_sync(c, timeout=25)
                else:
                    r = await d.mc.commands.send_path_discovery_sync(c, timeout=25)
            res.append({"ok": bool(r), "rtt_ms": int((time.time() - t0) * 1000) if r else None})
        except Exception as e:
            res.append({"ok": False, "rtt_ms": None, "err": str(e)})
        await asyncio.sleep(1)
    good = [x["rtt_ms"] for x in res if x["ok"]]
    return {"name": c.get("adv_name"), "method": "status" if is_rpt else "path_discovery",
            "sent": n, "received": len(good), "min": min(good) if good else None,
            "avg": int(sum(good) / len(good)) if good else None, "max": max(good) if good else None, "tries": res}


async def op_path_discovery(body):
    d = dev_of(body)
    c = d.contact(body["key"])
    async with d.lock:
        r = await d.mc.commands.send_path_discovery_sync(c, timeout=40)
    if not r:
        raise ValueError(tr("brak odpowiedzi (kontakt poza zasięgiem?)"))
    p = dict(r.payload) if hasattr(r, "payload") and isinstance(r.payload, dict) else (r if isinstance(r, dict) else {})
    out = {"raw": {k: v for k, v in p.items()}}
    for key in ("out_path", "in_path"):
        v = p.get(key)
        if v:
            size = int(p.get(key + "_hash_len") or p.get("path_hash_len") or 1)
            out[key + "_resolved"] = resolve_path(v if isinstance(v, str) else bytes(v).hex(), size)
    return out


async def op_trace(body):
    d = dev_of(body, tx=True)
    hops = body["hops"]  # lista kluczy kontaktow (repeaterow) w kolejnosci
    size = int(body.get("hash_bytes", 2))
    if size not in (1, 2, 4, 8):
        raise ValueError(tr("długość skrótu musi wynosić 1, 2, 4 albo 8 bajtów"))
    hashes = [d.contact(k)["public_key"][:size * 2] for k in hops]
    tag = int(time.time()) & 0xFFFFFFFF
    async with d.lock:
        r = await d.mc.commands.send_trace(auth_code=0, tag=tag, flags={1: 0, 2: 1, 4: 2, 8: 3}[size], path=",".join(hashes))  # flagi: rozmiar skrotu = 1 << flagi
        if r.type == EventType.ERROR:
            raise ValueError(f"trace: {r.payload}")
        ev = await d.mc.wait_for_event(EventType.TRACE_DATA, timeout=40)
    if ev is None:
        raise ValueError(tr("brak odpowiedzi trace (trasa niedostępna?)"))
    p = ev.payload
    path = []
    for h in p.get("path", []):
        hh = h.get("hash") if isinstance(h, dict) else None
        path.append({"hash": hh, "snr": h.get("snr") if isinstance(h, dict) else None,
                     "names": resolve_hash(hh) if hh else []})
    return {"path": path, "sent_hashes": hashes, "raw": {k: v for k, v in p.items() if k != "path"}}


# ---------------------------------------------------------------- API: wykresy, dziennik
async def op_samples(body):
    since = now() - float(body.get("hours", 24)) * 3600
    q, args = "select ts,device,noise,rssi,snr,recv,errors,sent,bat from samples where ts>?", [since]
    if body.get("device"):  # opcjonalnie jedno zrodlo (radio albo rpt:<klucz>), zeby nie wozic danych wszystkich
        q += " and device=?"
        args.append(str(body["device"]))
    rows = db.execute(q + " order by ts", args).fetchall()
    names = {}
    for pk, c in all_contacts().items():
        names["rpt:" + pk[:8]] = c.get("adv_name")
    for d in devices.values():
        names[d.id] = d.name
    return {"rows": [dict(zip(["ts", "device", "noise", "rssi", "snr", "recv", "errors", "sent", "bat"], r)) for r in rows],
            "names": names}


async def op_rxlog(body):
    rows = db.execute("select ts,device,snr,rssi,info from rxlog order by ts desc limit ?",
                      (int(body.get("limit", 300)),)).fetchall()
    return [dict(zip(["ts", "device", "snr", "rssi", "info"], r)) for r in rows]


async def op_rxlog_stats(body):
    since = now() - float(body.get("hours", 24)) * 3600
    rows = db.execute("select device, count(*), avg(snr), avg(rssi) from rxlog where ts>? group by device",
                      (since,)).fetchall()
    return [{"device": r[0], "n": r[1], "snr": r[2], "rssi": r[3]} for r in rows]


# ---------------------------------------------------------------- testy
ROUTE_RE = re.compile(r"\b((?:[0-9a-f]{2}){1,3}(?:,(?:[0-9a-f]{2}){1,3})+)\b", re.I)


def parse_bot_reply(text):
    """Odpowiedz bota w stylu "@[nazwa] 477b,2d8c,cafe (3 hops) | 5.6s | 32.0km": trasa, liczba hopow, czas i dystans."""
    out = {"route": None, "bot_hops": None, "bot_time_s": None, "bot_km": None}
    m = ROUTE_RE.search(text)
    if m:
        out["route"] = m.group(1)
    m = re.search(r"\((\d+)\s*hops?\)", text, re.I)
    if m:
        out["bot_hops"] = int(m.group(1))
    m = re.search(r"\|\s*(\d+(?:[.,]\d+)?)\s*s\b", text)
    if m:
        out["bot_time_s"] = float(m.group(1).replace(",", "."))
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*km\b", text, re.I)
    if m:
        out["bot_km"] = float(m.group(1).replace(",", "."))
    return out


def find_reply(me, chan, t0):
    """Najlepsza odpowiedz skierowana do nas: (czas, urzadzenie, nadawca, tresc) albo None."""
    for r in find_replies(me, chan, t0):
        if r["direct"]:
            return (r["ts"], r["dev"], r["sender"], r["body"])
    return None


def mentions(me, body):
    """Czy tresc zwraca sie do nas. Boty robia to roznie: @[nazwa], @nazwa albo sama nazwa, czasem bez emoji."""
    if not me:
        return False
    if f"@[{me}]" in body:
        return True
    plain = re.sub(r"[^\w\s\-./()]", "", me).strip()  # nazwa bez emoji i ozdobnikow
    for name in {me.strip(), plain}:
        if not name:
            continue
        # caly wyraz: "SP5ABC" nie pasuje do "SP5ABC-RPT" ani "SP5ABCD"; sama nazwa (bez @) tylko gdy ma co najmniej 4 znaki
        at = "@" if len(name) < 4 else "@?"
        if re.search(r"(?<![\w\-])" + at + re.escape(name) + r"(?![\w\-])", body, re.I):
            return True
    return False


REPLY_LOOK = re.compile(r"\bhops?\b|\bpong\b|\bpaths?\b|\bsnr\b|\brssi\b|\back\b|\bcopy\b|^\s*[0-9a-f]{2,6}:\s", re.I)
QUERY_LOOK = re.compile(r"^\s*(t|test|mt|p|ping|path)\s*[.!?]*\s*$", re.I)
LIKELY_WINDOW_S = 45


def find_replies(me, chan, t0):
    """Odpowiedzi na nasz test, od wszystkich botow, ze wszystkich podlaczonych radiow (kanal rozpoznajemy po kluczu).
    direct=True: zawiera nasza nazwe. direct=False: wyglada na odpowiedz bota bez nazwy adresata i przyszla zaraz po
    naszym zapytaniu; 'others' to osoby, ktore pytaly w tym czasie (wtedy nie wiadomo, czyja to odpowiedz)."""
    if not me:
        return []
    key = None
    for dv in devices.values():
        ids = getattr(dv, "chan_ids", None) or []
        if 0 <= chan < len(ids) and ids[chan] and any(ts >= t0 and ch == chan for ts, ch, _ in dv.recent_chan):
            key = ids[chan]
            break
    heard = []
    for dv in devices.values():
        ids = getattr(dv, "chan_ids", None) or []
        for ts, ch, tx in list(dv.recent_chan):
            same = (0 <= ch < len(ids) and ids[ch] == key) if key and ids else ch == chan
            if same and ts >= t0 - 30:
                sender, body = split_sender(tx)
                heard.append((ts, dv.id, sender, body))
    heard.sort(key=lambda x: x[0])
    asked, out, seen = [], [], set()
    for ts, dev, sender, body in heard:
        if QUERY_LOOK.match(body):
            if sender != me and sender not in asked:
                asked.append(sender)
            continue
        if ts < t0 or sender == me or (sender, body) in seen:
            continue
        seen.add((sender, body))
        is_bot = "bot" in sender.lower()
        if mentions(me, body):
            out.append({"ts": ts, "dev": dev, "sender": sender, "body": body, "direct": True, "bot": is_bot or bool(REPLY_LOOK.search(body)), "others": []})
        elif is_bot and "@" not in body and ts - t0 <= LIKELY_WINDOW_S and REPLY_LOOK.search(body):
            out.append({"ts": ts, "dev": dev, "sender": sender, "body": body, "direct": False, "bot": True, "others": list(asked)})
    out.sort(key=lambda r: (not r["direct"], not r["bot"], r["ts"]))  # najpierw do nas i od botow, potem wg czasu
    return out


async def run_test(d, body, tid):
    steps = body.get("steps", {})
    text = body.get("text", "T")
    chan = bot_channel_for(d)
    listen = int(body.get("listen", 90))
    log = []

    async def say(s):
        log.append({"t": time.strftime("%H:%M:%S"), "s": s})
        await broadcast({"type": "test", "id": tid, "device": d.id, "log": log, "done": False})

    try:
        if steps.get("adv_rpt"):
            c = find_rpt(d, body.get("rpt_key"))
            r = None
            async with d.lock:
                r = await d.mc.commands.send_cmd(c, "advert")
            await say(tr("anons repeatera {name} (komenda): {result}", name=c.get("adv_name"), result=r.type.name))
            await asyncio.sleep(20)
        if steps.get("adv_self"):
            async with d.lock:
                r = await d.mc.commands.send_advert(flood=True)
            await say(tr("anons {name} (flood): {result}", name=d.name, result=r.type.name))
            await asyncio.sleep(25)
        t0 = now()
        async with d.lock:
            r = await d.mc.commands.send_chan_msg(chan, text)
        await say(tr("wysłano '{text}' na kanał #bot (miejsce {chan}): {result}; nasłuch do {s} s", text=text, chan=chan, result=r.type.name, s=listen))
        me = d.mc.self_info.get("name", "")
        await store_message(d.id, "chan", chan, "", me, text, 0, None, "out", int(time.time()))
        reply, stop = None, t0 + listen
        while now() < stop:
            await asyncio.sleep(1)
            found = find_replies(me, chan, t0)
            if any(r["direct"] for r in found):  # mamy odpowiedz do nas: jeszcze chwila na pozostale boty
                stop = min(stop, min(r["ts"] for r in found if r["direct"]) + 10)
        found = find_replies(me, chan, t0)
        reply = find_reply(me, chan, t0)
        likely = [r for r in found if not r["direct"]]
        got = {tx for dv in devices.values() for ts, ch, tx in dv.recent_chan if ts >= t0 and ch == chan}
        bot = [reply[2] + ": " + reply[3]] if reply else []
        parsed = parse_bot_reply(reply[3]) if reply else {"route": None, "bot_hops": None, "bot_time_s": None, "bot_km": None}
        route = parsed["route"]
        names = []
        if route:
            for h in route.split(","):
                n = resolve_hash(h)
                names.append(f"{h}={'/'.join(n) if n else '?'}")
        result = {"text": text, "listened": len(got), "bot_reply": bot[0] if bot else None, "route": route,
                  "route_names": names, "hops": len(route.split(",")) if route else None, "log": log,
                  "bot_hops": parsed["bot_hops"], "bot_time_s": parsed["bot_time_s"], "bot_km": parsed["bot_km"],
                  "reply_after_s": round(reply[0] - t0, 1) if reply else None, "heard_by": reply[1] if reply else None,
                  "replies": [{"from": r["sender"], "text": r["body"], "after_s": round(r["ts"] - t0, 1), "heard_by": r["dev"]} for r in found if r["direct"]],
                  "likely": [{"from": r["sender"], "text": r["body"], "after_s": round(r["ts"] - t0, 1), "others": r["others"]} for r in likely]}
        await say(tr("odpowiedź bota: {reply} | odebrano wiadomości: {n}", reply=bot[0][:120] if bot else tr("BRAK"), n=len(got)))
        if reply:
            await say(tr("odpowiedź po {s} s, usłyszało: {dev}", s=round(reply[0] - t0, 1), dev=reply[1]))
        if names:
            await say(tr("trasa: {route}", route=" > ".join(names)))
        for r in [r for r in found if r["direct"]][1:]:
            await say(tr("odpowiedział też po {s} s: {reply}", s=round(r["ts"] - t0, 1), reply=(r["sender"] + ": " + r["body"])[:120]))
        for r in likely:
            await say(tr("prawdopodobnie do Ciebie (bez Twojej nazwy) po {s} s: {reply}", s=round(r["ts"] - t0, 1), reply=(r["sender"] + ": " + r["body"])[:120]))
            if r["others"]:
                await say(tr("uwaga: w tym czasie pytał też: {names}, więc to może być odpowiedź dla kogoś z nich", names=", ".join(r["others"])))
    except Exception as e:
        result = {"error": f"{type(e).__name__}: {e}", "log": log}
        await say(tr("błąd: {why}", why=result["error"]))
    db.execute("insert into tests(id,ts,device,text,result) values(?,?,?,?,?)",
               (tid, now(), d.id, text, json.dumps(result, ensure_ascii=False)))
    db.commit()
    await broadcast({"type": "test", "id": tid, "device": d.id, "log": log, "done": True, "result": result})


async def op_run_test(body):
    d = dev_of(body, tx=True)
    tid = int(now() * 1000)
    asyncio.create_task(run_test(d, body, tid))
    return {"id": tid}


async def op_tests(body):
    rows = db.execute("select id,ts,device,text,result from tests order by ts desc limit 50").fetchall()
    return [{"id": r[0], "ts": r[1], "device": r[2], "text": r[3], "result": json.loads(r[4])} for r in rows]



# ---------------------------------------------------------------- API: dostep zdalny (tylko lokalnie)
async def op_db_info(body):
    return db_overview()


async def op_db_config(body):
    r = retention_cfg()
    for k in r:
        if k in body:
            try:
                v = int(body[k])
            except (TypeError, ValueError):
                raise ValueError(tr("liczba dni: wpisz liczbę (0 = bez przycinania)"))
            if not (v == 0 or 1 <= v <= 3650):
                raise ValueError(tr("liczba dni: 1–3650 albo 0 (bez przycinania)"))
            r[k] = v
    CFG["retention"] = r
    save_config()
    return db_overview()


async def op_db_prune(body):
    out = await prune_old()
    return {"result": out, "info": db_overview()}


async def op_db_compact(body):
    size = os.path.getsize(DB_PATH)
    free = shutil.disk_usage(DATA).free
    if free < size * 1.3:
        raise ValueError(tr("za mało wolnego miejsca na dysku do kompaktowania (potrzeba ok. {mb} MB)", mb=int(size * 1.3 / 1e6)))
    db.commit()
    await asyncio.sleep(0)
    db.execute("vacuum")  # krotka przerwa w pracy programu (sekundy); plik robi sie tak maly, jak dane
    db.execute("pragma wal_checkpoint(truncate)")
    after = os.path.getsize(DB_PATH)
    return {"before": size, "after": after, "info": db_overview()}


async def op_remote_status(body):
    return REMOTE.status()


async def op_remote_set_password(body):
    REMOTE.set_password(body["password"])
    return True


async def op_remote_totp(body):
    if not body.get("enable"):
        REMOTE.set_totp(False)
        return {"enabled": False}
    secret = REMOTE.set_totp(True)
    uri = REMOTE.otpauth_uri()
    return {"enabled": True, "secret": secret, "uri": uri, "svg": qr_svg(uri)}


async def op_remote_config(body):
    c = REMOTE.cfg
    if body.get("mode") in ("quick", "named"):
        c["mode"] = body["mode"]
    if body.get("token"):
        c["token"] = body["token"].strip()
    if "hostname" in body:
        c["hostname"] = (body["hostname"] or "").strip()
    if "auto_stop_min" in body:
        c["auto_stop_min"] = max(0, min(int(body["auto_stop_min"]), 1440))
    if "safe" in body:
        c["safe"] = bool(body["safe"])
    REMOTE.save()
    return REMOTE.status()


async def op_remote_start(body):
    await REMOTE.start()
    return REMOTE.status()


async def op_remote_stop(body):
    await REMOTE.stop()
    return REMOTE.status()


async def op_remote_ts_status(body):
    try:
        lan_bind = not ipaddress.ip_address(HOST).is_loopback  # czy serwer slucha tez poza tym komputerem (wtedy dziala adres Tailscale bez HTTPS)
    except ValueError:
        lan_bind = True
    st = await ts_status(CFG["port"], lan_bind)
    st["allow"] = bool(REMOTE.cfg.get("ts_allow"))
    st["has_password"] = REMOTE.has_password()
    st["safe"] = bool(REMOTE.cfg.get("safe"))
    st["marker"] = os.path.exists(REMOTE.marker("tailscale"))  # nasz instalator go zainstalowal: tylko wtedy mozna go odinstalowac
    st["platform"] = "windows" if os.name == "nt" else "linux"
    return st


async def op_remote_ts_config(body):
    if "allow" in body:
        if body["allow"] and not REMOTE.has_password():
            raise ValueError(tr("najpierw ustaw hasło dostępu zdalnego"))
        REMOTE.cfg["ts_allow"] = bool(body["allow"])
        REMOTE.save()
    msg = ""
    if "https" in body:
        msg = await ts_set_https(CFG["port"], bool(body["https"]))
    st = await op_remote_ts_status({})
    st["message"] = msg
    return st


async def op_remote_cf_install(body):
    tag = await REMOTE.cf_install()
    return {"version": tag, "status": REMOTE.status()}


async def op_remote_cf_remove(body):
    await REMOTE.cf_remove()
    return REMOTE.status()


async def op_remote_ts_install(body):
    msg = await ts_install(REMOTE)
    st = await op_remote_ts_status({})
    st["message"] = msg
    return st


async def op_remote_ts_remove(body):
    msg = await ts_remove(REMOTE, CFG["port"], bool(body.get("uninstall")))
    st = await op_remote_ts_status({})
    st["message"] = msg
    return st


async def op_remote_logout_all(body):
    REMOTE.sessions.clear()
    return True


SKIP = {"op_find_rpt"}
OPS = {n[3:]: f for n, f in list(globals().items()) if n.startswith("op_") and n not in SKIP}


# ---------------------------------------------------------------- HTTP

CSP = ("default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; "
       "img-src 'self' data: blob: https://tile.openstreetmap.org https://*.tile.opentopomap.org https://*.basemaps.cartocdn.com; media-src 'self' blob:; connect-src 'self' ws: wss:; frame-ancestors 'none'; "
       "base-uri 'none'; form-action 'self'")


def is_loopback(request):
    """Czy zadanie przyszlo z tego samego komputera (adres rownorzedny gniazda, nie naglowki)."""
    try:
        ip = ipaddress.ip_address((request.remote or "127.0.0.1").split("%")[0])
    except ValueError:
        return False
    if ip.version == 6 and ip.ipv4_mapped:
        ip = ip.ipv4_mapped
    return ip.is_loopback


@web.middleware
async def guard(request, handler):
    """Tunel (naglowki Cloudflare): logowanie plus lista blokad. Siec lokalna (inny adres niz ten komputer): logowanie, bez blokad.
    Zadania z 127.0.0.1 bez naglowkow tunelu (przegladarka na tym samym komputerze) przechodza bez logowania."""
    set_from_request(request)
    src = Remote.source(request)  # local | lan | cloudflare | tailscale | proxy
    tunnel = src in ("cloudflare", "proxy")
    ts = src == "tailscale"
    lan = src == "lan" and not LAN_OPEN
    if not tunnel and not ts and not lan:
        return await handler(request)
    remote_like = tunnel or ts  # poza zwykla siecia lokalna: lista blokad jak przy tunelu
    path = request.path
    if tunnel:
        IS_REMOTE.set(True)
        if not REMOTE.active():
            return web.json_response({"ok": False, "error": tr("dostęp zdalny jest wyłączony")}, status=403)
    elif ts:
        IS_REMOTE.set(True)
        if not REMOTE.cfg.get("ts_allow"):  # sama instalacja Tailscale niczego nie otwiera: trzeba to wlaczyc w zakladce Dostep zdalny
            return web.json_response({"ok": False, "error": tr("dostęp przez Tailscale jest wyłączony (włącz go w zakładce Dostęp zdalny)")}, status=403)
        if not REMOTE.has_password():
            return web.json_response({"ok": False, "error": tr("najpierw ustaw hasło dostępu zdalnego")}, status=403)
    elif not REMOTE.has_password():
        msg = tr("dostęp z sieci lokalnej wymaga hasła: na serwerze uruchom python server.py --set-password")
        if path.startswith("/api/") or path == "/ws":
            return web.json_response({"ok": False, "error": msg}, status=403)
        return web.Response(text=msg, status=403, content_type="text/plain", charset="utf-8")
    origin = request.headers.get("Origin")
    if origin and origin.split("://", 1)[-1] != request.host:
        return web.json_response({"ok": False, "error": tr("niedozwolone źródło żądania")}, status=403)
    if request.method == "POST" and "application/json" not in request.headers.get("Content-Type", ""):
        return web.json_response({"ok": False, "error": tr("wymagany JSON")}, status=415)
    if path in PUBLIC_PATHS:
        return await handler(request)
    if not REMOTE.valid_session(request.cookies.get("mc_sid")):
        if path.startswith("/api/") or path == "/ws":
            return web.json_response({"ok": False, "error": tr("wymagane logowanie"), "login": True}, status=401)
        raise web.HTTPFound("/login")
    if remote_like and path.startswith("/api/"):
        op = path[5:]
        if not REMOTE.op_allowed(op):
            why = " " + tr("(tryb bezpieczny)") if REMOTE.cfg["safe"] and op not in ("backup_restore",) else ""
            return web.json_response({"ok": False, "error": tr("operacja '{op}' jest zablokowana przy dostępie zdalnym", op=op) + why},
                                     status=403)
    return await handler(request)


async def add_headers(request, response):
    response.headers.setdefault("Content-Security-Policy", CSP)
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    if Remote.is_remote_request(request):
        response.headers["Cache-Control"] = "no-store"
    elif request.path.startswith("/static/"):
        # pliki strony (map.js, i18n.js, lang/*.json) maja ETag, ale bez tego naglowka przegladarka potrafi trzymac stara kopie
        # godzinami i laczyc ja z nowym index.html po aktualizacji; no-cache = zawsze pytaj serwer (304, gdy bez zmian)
        response.headers.setdefault("Cache-Control", "no-cache")


async def handle_login(request):
    try:
        body = await request.json()
    except Exception:
        body = {}
    ip = Remote.client_ip(request) if Remote.is_remote_request(request) else (request.remote or "local") if not is_loopback(request) else "local"
    try:
        sid = REMOTE.login(ip, str(body.get("password", "")), str(body.get("code", "")))
    except PermissionError as e:
        await asyncio.sleep(1)  # spowalnia zgadywanie
        return web.json_response({"ok": False, "error": str(e)}, status=401)
    resp = web.json_response({"ok": True})
    secure = Remote.source(request) == "cloudflare" or request.headers.get("X-Forwarded-Proto") == "https"  # zwykle http po adresie Tailscale: ciasteczko Secure nie zadzialaloby
    resp.set_cookie("mc_sid", sid, httponly=True, secure=secure, samesite="Strict",
                    max_age=8 * 3600, path="/")
    return resp


async def handle_logout(request):
    sid = request.cookies.get("mc_sid")
    REMOTE.sessions.pop(sid, None)
    resp = web.json_response({"ok": True})
    resp.del_cookie("mc_sid", path="/")
    return resp


async def handle_auth_info(request):
    return web.json_response({"ok": True, "data": {"totp": REMOTE.cfg["totp_enabled"], "has_password": REMOTE.has_password()}})


async def favicon(request):
    return web.FileResponse(os.path.join(WEB, "favicon.svg"),
                            headers={"Content-Type": "image/svg+xml", "Cache-Control": "public, max-age=86400"})


async def login_page(request):
    return web.Response(text=versioned_page("login.html"), content_type="text/html", charset="utf-8", headers={"Cache-Control": "no-store"})


async def handle_api(request):
    op = request.match_info["op"]
    f = OPS.get(op)
    if f is None:
        return web.json_response({"ok": False, "error": tr("nieznana operacja")}, status=404)
    try:
        body = await request.json() if request.can_read_body else {}
    except Exception:
        body = {}
    try:
        return web.json_response({"ok": True, "data": await f(body)}, dumps=lambda o: json.dumps(o, default=str))
    except Exception as e:
        traceback.print_exc()
        return web.json_response({"ok": False, "error": f"{e}" or type(e).__name__})


async def handle_ws(request):
    ws = web.WebSocketResponse(heartbeat=25)
    await ws.prepare(request)
    clients.add(ws)
    try:
        async for msg in ws:
            if msg.type in (WSMsgType.ERROR, WSMsgType.CLOSE):
                break
    finally:
        clients.discard(ws)
    return ws


def asset_version():
    """Wersja plikow strony (z rozmiaru i czasu zmiany): doklejana do adresow skryptow, wiec po aktualizacji przegladarka
    pobiera nowe pliki nawet wtedy, gdy ma w pamieci stara kopie pod dawnym adresem (bez Ctrl+F5)."""
    h = hashlib.sha1()
    for rel in ("map.js", "i18n.js", os.path.join("lang", "en.json")):
        try:
            st = os.stat(os.path.join(WEB, rel))
            h.update(f"{rel}:{st.st_size}:{st.st_mtime_ns}".encode())
        except OSError:
            pass
    return h.hexdigest()[:10]


def versioned_page(name):
    with open(os.path.join(WEB, name), encoding="utf-8") as f:
        html = f.read()
    v = asset_version()
    return html.replace('src="/static/i18n.js"', f'src="/static/i18n.js?v={v}"').replace('src="/static/map.js"', f'src="/static/map.js?v={v}"')


async def index(request):
    return web.Response(text=versioned_page("index.html"), content_type="text/html", charset="utf-8", headers={"Cache-Control": "no-store"})


RPT_POLL_RETRY_S = 180


def rpt_poll_jobs():
    """Zbierane repeatery: jedno zadanie na klucz (gdy ustawiono go przez kilka radii, bierzemy najczestsze zbieranie)."""
    jobs = {}
    for p in CFG["rpt_poll"]:
        j = jobs.setdefault(p["key"], {"key": p["key"], "every_min": p["every_min"], "devices": []})
        j["every_min"] = min(j["every_min"], p["every_min"])
        j["devices"].append(p["device"])
    return list(jobs.values())


def rpt_pollers(job):
    """Polaczone radia, ktore znaja repeater: najpierw te wskazane w ustawieniach, potem pozostale."""
    out = []
    for d in sorted(devices.values(), key=lambda x: x.id not in job["devices"]):
        if d.enabled and d.connected():
            try:
                d.contact(job["key"])
            except Exception:
                continue
            out.append(d)
    return out


async def sampler():
    await asyncio.sleep(20)
    last_poll, last_nb, last_prune = {}, {}, 0.0
    while True:
        if now() - last_prune > 86400:  # raz na dobe: stare statystyki zasiegu, dziennik odbioru i pomiary
            last_prune = now()
            try:
                prune_coverage()
                await prune_old()
            except Exception:
                traceback.print_exc()
        for d in list(devices.values()):
            try:
                await d.sample()
                await d.link_ping()
                if d.connected() and not d.bot_only and d.cont.get("complete") and now() - d.last_sync > 1800:  # co 30 min pelna zgodnosc z tabela radia
                    await sync_contacts(d)
            except Exception:
                traceback.print_exc()
        for p in rpt_poll_jobs():
            k = p["key"]
            if now() - last_poll.get(k, 0) < p["every_min"] * 60:
                continue
            ok = False
            for d in rpt_pollers(p)[:2]:  # najpierw radio ustawione przy zbieraniu, potem kazde inne polaczone, ktore zna repeater
                try:
                    await op_rpt_status({"device": d.id, "key": k})
                    ok = True
                except Exception:
                    continue
                if now() - last_nb.get(k, 0) >= 3600:  # raz na godzine lista sasiadow repeatera do statystyk zasiegu
                    last_nb[k] = now()
                    try:
                        await op_rpt_neighbours({"device": d.id, "key": k})
                    except Exception:
                        pass
                break
            last_poll[k] = now() if ok else now() - p["every_min"] * 60 + RPT_POLL_RETRY_S  # po porazce ponowna proba za kilka minut
        await asyncio.sleep(min(CFG["sample_every_s"], 60))


def quiet_loop_errors(loop, ctx):
    """Przegladarka zamykajaca karte albo odswiezajaca strone konczy polaczenie nagle; Windows zglasza wtedy blad 10053/10054, a asyncio
    wypisuje dlugi, niegrozny slad. Te dwa bledy pomijamy, wszystkie pozostale ida do zwyklej obslugi."""
    exc = ctx.get("exception")
    if isinstance(exc, (ConnectionResetError, ConnectionAbortedError)) and getattr(exc, "winerror", None) in (10053, 10054):
        return
    loop.default_exception_handler(ctx)


async def on_startup(app):
    asyncio.get_running_loop().set_exception_handler(quiet_loop_errors)
    for cfg in CFG["devices"]:
        add_device_obj(cfg)
    app["sampler"] = asyncio.create_task(sampler())
    app["wake_watch"] = asyncio.create_task(wake_watch())
    app["position_filler"] = asyncio.create_task(position_filler())
    app["coverage_backfill"] = asyncio.create_task(backfill_coverage())
    app["auto_update"] = asyncio.create_task(auto_update_loop())


async def on_cleanup(app):
    try:
        await REMOTE.stop()
    except Exception:
        pass
    for d in list(devices.values()):
        if d.task:
            d.task.cancel()
        await d.disconnect()
    db.commit()


def make_app():
    app = web.Application(middlewares=[guard])
    app.on_response_prepare.append(add_headers)
    app.router.add_get("/", index)
    app.router.add_get("/login", login_page)
    app.router.add_get("/favicon.svg", favicon)
    app.router.add_get("/favicon.ico", favicon)
    app.router.add_get("/ws", handle_ws)
    app.router.add_post("/api/auth_login", handle_login)
    app.router.add_post("/api/auth_logout", handle_logout)
    app.router.add_post("/api/auth_info", handle_auth_info)
    app.router.add_post("/api/{op}", handle_api)
    app.router.add_static("/static/", WEB)
    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)
    return app


def set_password_cli():
    import getpass
    pw = getpass.getpass(tr("Nowe hasło (min. 12 znaków): "))
    if pw != getpass.getpass(tr("Powtórz hasło: ")):
        sys.exit(tr("hasła się różnią"))
    REMOTE.set_password(pw)
    print(tr("Hasło zapisane."))


def main():
    if "--set-password" in sys.argv:
        return set_password_cli()
    app = make_app()
    shown = "127.0.0.1" if HOST in ("0.0.0.0", "::") else HOST
    print(f"MeshCore PC {APP_VERSION}: http://{shown}:{CFG['port']}  (dane: {DATA})")
    if not ipaddress.ip_address(HOST).is_loopback and not LAN_OPEN and not REMOTE.has_password():
        print(tr("UWAGA: nasłuch w sieci lokalnej, ale hasło nie jest ustawione; zdalne połączenia będą odrzucane. Ustaw je: python server.py --set-password"))
    if "--open" in sys.argv:  # start.bat: otworz strone w domyslnej przegladarce po uruchomieniu serwera
        import threading, webbrowser
        threading.Timer(2.0, lambda: webbrowser.open(f"http://127.0.0.1:{CFG['port']}")).start()
    web.run_app(app, host=HOST, port=CFG["port"], print=None)


if __name__ == "__main__":
    main()
