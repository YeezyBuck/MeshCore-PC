"""Wersja programu, schemat bazy i konfiguracja domyslna oraz migracje danych przy aktualizacji.

Serwer uzywa tego modulu przy starcie, a instalator wywoluje go z linii polecen:

    python migrate.py --data <folder_danych> --check     # co trzeba zmienic (nic nie zmienia)
    python migrate.py --data <folder_danych>             # wykonaj migracje (przed zmiana robi kopie)

Kody wyjscia: 0 = ok, 2 = blad, 3 = dane pochodza z NOWSZEJ wersji programu (nie wolno ich zmieniac).
"""
import argparse, json, os, shutil, sqlite3, sys, time

BASE = os.path.dirname(os.path.abspath(__file__))
SCHEMA_VERSION = 3   # zwiekszaj przy kazdej zmianie bazy i dopisz migracje do MIGRATIONS
CONFIG_VERSION = 1


def app_version():
    try:
        with open(os.path.join(BASE, "VERSION"), encoding="utf-8") as f:
            return f.read().strip() or "0"
    except OSError:
        return "0"


APP_VERSION = app_version()

DEFAULT_CONFIG = {
    "port": 8765,
    "home": None,        # {"lat": .., "lon": ..} do liczenia odleglosci; None = pozycja wybranego urzadzenia
    "rpt_name": "",      # domyslny repeater (nazwa kontaktu), opcjonalnie
    "bot_channel": 1,
    "sample_every_s": 300,
    "rpt_poll": [],
    "auto_position_lookup": True,  # brakujace pozycje kontaktow dopytuje w Litescope i dopisuje do radia (wylacz: false)
    "devices": [],       # companiony dodaje sie w aplikacji (karta Urzadzenia)
}

SCHEMA = """
create table if not exists messages(
  id integer primary key, ts real, dkey text unique, kind text, chan integer, peer text,
  sender text, text text, hops integer, snr real, direction text, devices text);
create index if not exists ix_msg_ts on messages(ts);
create table if not exists samples(
  ts real, device text, noise real, rssi real, snr real, recv integer, errors integer, sent integer, bat integer);
create index if not exists ix_samples on samples(device, ts);
create table if not exists rxlog(ts real, device text, snr real, rssi real, info text);
create index if not exists ix_rxlog on rxlog(ts);
create table if not exists nodes(
  key text primary key, name text, type integer, lat real, lon real, first_seen real, last_seen real,
  adv_ts integer default 0, flags integer default 0, heard integer default 0);
create table if not exists tests(
  id integer primary key, ts real, device text, text text, result text);
create table if not exists channels(
  secret text primary key, name text, first_seen real, last_seen real);
create table if not exists radio_events(
  id integer primary key, ts real, device text, kind text, data text);
create index if not exists ix_radio_events on radio_events(device, ts);
create table if not exists radio_state(
  ts real, device text, contacts integer, max_contacts integer, channels integer, max_channels integer,
  uptime integer, keys text, names text, prefs text);
create index if not exists ix_radio_state on radio_state(device, ts);
create table if not exists coverage(
  device text, key text, day text, n integer, snr_max real, snr_sum real, rssi_max real, last real, direct integer,
  primary key(device, key, day));
create index if not exists ix_coverage_day on coverage(day);
create table if not exists read_state(key text primary key, ts real);
create table if not exists shared_channels(
  me text, secret text, name text, removed integer default 0, ts real, primary key(me, secret));
"""
# kolumny dodane po pierwszych wersjach: (tabela, kolumna, definicja)
LATE_COLUMNS = [("messages", "status", "text"), ("messages", "info", "text"), ("messages", "via", "text"), ("nodes", "pos_src", "text"), ("nodes", "lookup_ts", "real"),
                ("messages", "me", "text"),  # me = poczatek klucza naszego radia (rozmowy prywatne)
                ("messages", "chan_key", "text")]  # skrot klucza kanalu (numer miejsca w kazdym radiu bywa inny)
EXPECTED = {"messages": None, "samples": None, "rxlog": None, "nodes": None, "tests": None, "channels": None,
            "radio_events": None, "radio_state": None, "shared_channels": None, "coverage": None, "read_state": None}


class NewerData(Exception):
    pass


def resolve_data_dir(base=BASE):
    """Folder danych: zmienna MESHCORE_DATA, potem plik datadir.txt obok programu, na koncu <program>/data."""
    env = os.environ.get("MESHCORE_DATA")
    if env:
        return env
    try:
        with open(os.path.join(base, "datadir.txt"), encoding="utf-8-sig") as f:
            line = f.readline().strip()
        if line:
            return os.path.expandvars(os.path.expanduser(line))
    except OSError:
        pass
    return os.path.join(base, "data")


def ensure_schema(db):
    db.executescript(SCHEMA)
    for table, col, decl in LATE_COLUMNS:
        try:
            db.execute(f"alter table {table} add column {col} {decl}")
        except sqlite3.OperationalError:
            pass  # kolumna juz jest


def _db_state(path):
    """Opis stanu bazy bez zmieniania czegokolwiek: (istnieje, user_version, brakujace_tabele, brakujace_kolumny)."""
    if not os.path.exists(path) or os.path.getsize(path) == 0:
        return False, 0, list(EXPECTED), []
    con = sqlite3.connect(f"file:{path}?mode=ro", uri=True)
    try:
        ver = con.execute("pragma user_version").fetchone()[0]
        tables = {r[0] for r in con.execute("select name from sqlite_master where type='table'")}
        missing_t = [t for t in EXPECTED if t not in tables]
        missing_c = []
        for table, col, _ in LATE_COLUMNS:
            if table in tables and col not in {r[1] for r in con.execute(f"pragma table_info({table})")}:
                missing_c.append(f"{table}.{col}")
        return True, ver, missing_t, missing_c
    finally:
        con.close()


def plan(data_dir):
    """Co trzeba zrobic z danymi (nic nie zmienia). Zwraca slownik opisujacy zmiany."""
    db_path, cfg_path = os.path.join(data_dir, "mesh.db"), os.path.join(data_dir, "config.json")
    exists, ver, miss_t, miss_c = _db_state(db_path)
    if ver > SCHEMA_VERSION:
        raise NewerData(f"baza ma wersje schematu {ver}, ten program zna {SCHEMA_VERSION}")
    out = {"data_dir": data_dir, "app_version": APP_VERSION, "db_exists": exists, "db_from": ver, "db_to": SCHEMA_VERSION,
           "db_missing_tables": miss_t if exists else [], "db_missing_columns": miss_c, "config_exists": os.path.exists(cfg_path),
           "config_added": [], "config_from": None}
    out["db_pending"] = (not exists) or ver < SCHEMA_VERSION or bool(miss_t) or bool(miss_c)
    if out["config_exists"]:
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f)
        if int(cfg.get("config_version", 0)) > CONFIG_VERSION:
            raise NewerData(f"konfiguracja ma wersje {cfg.get('config_version')}, ten program zna {CONFIG_VERSION}")
        out["config_from"] = int(cfg.get("config_version", 0))
        out["config_added"] = [k for k in DEFAULT_CONFIG if k not in cfg and k != "config_version"]
    out["config_pending"] = (not out["config_exists"]) or bool(out["config_added"]) or (out["config_from"] or 0) < CONFIG_VERSION
    out["pending"] = out["db_pending"] or out["config_pending"]
    return out


def backup(data_dir, tag):
    """Kopia danych przed migracja: baza (bezpiecznie, takze z WAL), konfiguracja i ustawienia zdalne."""
    dest = os.path.join(data_dir, "upgrade_backup", time.strftime("%Y%m%d-%H%M%S") + "-" + tag)
    os.makedirs(dest, exist_ok=True)
    src_db = os.path.join(data_dir, "mesh.db")
    if os.path.exists(src_db) and os.path.getsize(src_db) > 0:
        a, b = sqlite3.connect(src_db), sqlite3.connect(os.path.join(dest, "mesh.db"))
        try:
            a.backup(b)
        finally:
            b.close()
            a.close()
    for name in ("config.json", "remote.json"):
        if os.path.exists(os.path.join(data_dir, name)):
            shutil.copy2(os.path.join(data_dir, name), os.path.join(dest, name))
    old = sorted(d for d in os.listdir(os.path.join(data_dir, "upgrade_backup")))
    for d in old[:-5]:  # zostaje 5 ostatnich
        shutil.rmtree(os.path.join(data_dir, "upgrade_backup", d), ignore_errors=True)
    return dest


def open_db(path):
    """Otwiera baze programu, tworzac lub uzupelniajac schemat; odmawia, gdy dane sa z nowszej wersji."""
    con = sqlite3.connect(path, check_same_thread=False)
    ver = con.execute("pragma user_version").fetchone()[0]
    if ver > SCHEMA_VERSION:
        con.close()
        raise NewerData(f"baza ma wersje schematu {ver}, ten program zna {SCHEMA_VERSION}")
    con.execute("pragma journal_mode=wal")
    ensure_schema(con)
    if ver < SCHEMA_VERSION:
        con.execute(f"pragma user_version={SCHEMA_VERSION}")
    con.commit()
    return con


def migrate_data(data_dir, do_backup=True):
    """Wykonuje migracje bazy i konfiguracji. Zwraca opis tego, co zrobiono."""
    p = plan(data_dir)
    os.makedirs(data_dir, exist_ok=True)
    p["backup"] = None
    if p["pending"] and (p["db_exists"] or p["config_exists"]) and do_backup:
        p["backup"] = backup(data_dir, f"v{p['db_from']}-to-v{SCHEMA_VERSION}")
    con = open_db(os.path.join(data_dir, "mesh.db"))
    con.close()
    cfg_path = os.path.join(data_dir, "config.json")
    cfg = {}
    if os.path.exists(cfg_path):
        with open(cfg_path, encoding="utf-8") as f:
            cfg = json.load(f)
    for k, v in DEFAULT_CONFIG.items():
        cfg.setdefault(k, json.loads(json.dumps(v)))
    cfg["config_version"] = CONFIG_VERSION
    with open(cfg_path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)
    return p


def describe(p, done=False):
    """Czytelny opis zmian (po polsku, bo to komunikaty dla uzytkownika instalatora)."""
    lines = []
    if not p["db_exists"]:
        lines.append("baza: zostanie utworzona nowa" if not done else "baza: utworzono nowa")
    elif p["db_pending"]:
        what = [f"schemat {p['db_from']} -> {p['db_to']}"] if p["db_from"] < p["db_to"] else []
        if p["db_missing_tables"]:
            what.append("brakujace tabele: " + ", ".join(p["db_missing_tables"]))
        if p["db_missing_columns"]:
            what.append("brakujace kolumny: " + ", ".join(p["db_missing_columns"]))
        lines.append("baza: " + ("zmieniono" if done else "do zmiany") + " (" + "; ".join(what) + ")")
    else:
        lines.append(f"baza: aktualna (schemat {p['db_from']})")
    if not p["config_exists"]:
        lines.append("konfiguracja: " + ("utworzono domyslna" if done else "zostanie utworzona domyslna"))
    elif p["config_pending"]:
        add = (", nowe ustawienia: " + ", ".join(p["config_added"])) if p["config_added"] else ""
        lines.append("konfiguracja: " + ("zaktualizowano" if done else "do aktualizacji") + add)
    else:
        lines.append("konfiguracja: aktualna")
    if p.get("backup"):
        lines.append("kopia danych przed zmianami: " + p["backup"])
    return lines


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data", help="folder danych (domyslnie jak w programie)")
    ap.add_argument("--check", action="store_true", help="tylko pokaz, co trzeba zmienic")
    ap.add_argument("--no-backup", action="store_true")
    ap.add_argument("--json", action="store_true", help="wynik jako JSON")
    a = ap.parse_args(argv)
    data = a.data or resolve_data_dir()
    try:
        p = plan(data) if a.check else migrate_data(data, do_backup=not a.no_backup)
    except NewerData as e:
        print("BLAD: dane pochodza z nowszej wersji programu: " + str(e), file=sys.stderr)
        return 3
    except (OSError, sqlite3.Error, ValueError) as e:
        print("BLAD: " + str(e), file=sys.stderr)
        return 2
    if a.json:
        print(json.dumps(p, ensure_ascii=False))
    else:
        for line in describe(p, done=not a.check):
            print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
