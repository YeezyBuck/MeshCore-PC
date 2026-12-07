"""Sprawdza, czy kazdy tekst interfejsu i serwera ma tlumaczenie w web/lang/<kod>.json.
    python tools/check_i18n.py            # lista brakow i nieuzywanych kluczy
"""
import ast, json, os, re, sys
from html.parser import HTMLParser

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
POLISH = re.compile(r"[a-ząćęłńóśźż]", re.I)
# teksty identyczne w obu jezykach
SAME = {"MeshCore PC", "BW [kHz]", "SF", "CR", "Multi-ACK", "1 B", "2 B", "3 B", "15 min", "30 min", "60 min", "6 h", "24 h",
        "gps", "gps_interval", "Język / Language", "Ping", "Status", "T", "P", "Mt", "SNR", "RSSI", "Repeater", "Room", "Sensor", "AA:BB:CC:DD:EE:FF", "mesh.example.com",
        "…", "Trace", "QR", "Hop", "Anons", "Litescope", "Letsmesh"} - {"Anons"}


def norm(s):
    return re.sub(r"\s+", " ", s).strip()


class Dom(HTMLParser):
    def __init__(self):
        super().__init__()
        self.skip, self.keys = 0, []

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style", "code"):
            self.skip += 1
        for k, v in attrs:
            if k in ("placeholder", "title", "aria-label") and v:
                self.add(v)

    def handle_endtag(self, tag):
        if tag in ("script", "style", "code"):
            self.skip -= 1

    def handle_data(self, data):
        if not self.skip:
            self.add(data)

    def add(self, s):
        s = norm(s)
        if len(re.findall(r"[^\W\d_]", s)) >= 2 and s not in SAME:
            self.keys.append(s)


def js_unquote(s):
    return s.replace("\\n", "\n").replace("\\'", "'").replace("\\\\", "\\")


def collect():
    keys = []
    for name in ("index.html", "login.html", "map.js"):
        src = open(os.path.join(ROOT, "web", name), encoding="utf-8").read()
        if name.endswith(".html"):
            d = Dom()
            d.feed(src)
            keys += d.keys
        keys += [js_unquote(m) for m in re.findall(r"(?<![\w.])t\('((?:\\.|[^'\\])*)'", src)]
        if name == "map.js":  # etykiety przyciskow w panelu szczegolow: b('tekst', ...)
            keys += [js_unquote(m) for m in re.findall(r"\bb\('((?:\\.|[^'\\])*)'", src)]
        for const in ("TABS", "PTYPE", "RL", "STATES"):
            m = re.search(r"const " + const + r" = (.*?)(?:;|\n  \.filter)", src, re.S)
            if m:
                vals = re.findall(r"'((?:\\.|[^'\\])*)'", m.group(1))
                if const == "TABS":
                    vals = vals[1::2]
                keys += [v for v in vals if v not in SAME]
    for name in ("server.py", "remote.py", "updater.py"):
        tree = ast.parse(open(os.path.join(ROOT, name), encoding="utf-8").read())
        for n in ast.walk(tree):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "tr" and n.args and isinstance(n.args[0], ast.Constant):
                keys.append(n.args[0].value)
    return list(dict.fromkeys(keys))


def main():
    keys = collect()
    bad = 0
    for f in sorted(os.listdir(os.path.join(ROOT, "web", "lang"))):
        if not f.endswith(".json"):
            continue
        d = json.load(open(os.path.join(ROOT, "web", "lang", f), encoding="utf-8"))
        missing = [k for k in keys if k not in d and k not in SAME]
        unused = [k for k in d if k not in keys]
        holes = [k for k in d if sorted(re.findall(r"\{\w+\}", k)) != sorted(re.findall(r"\{\w+\}", d[k]))]
        print(f"{f}: {len(keys)} tekstow, brakuje {len(missing)}, nieuzywane {len(unused)}, zle pola {{}}: {len(holes)}")
        for label, lst in (("BRAK", missing), ("NIEUZYWANY", unused), ("POLA", holes)):
            for k in lst:
                print(f"  {label}: {json.dumps(k, ensure_ascii=False)}")
        bad += len(missing) + len(holes)
    return bad


if __name__ == "__main__":
    sys.exit(1 if main() else 0)
