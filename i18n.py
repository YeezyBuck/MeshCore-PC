"""Tlumaczenia komunikatow serwera. Zrodlem (kluczem) jest tekst polski, tlumaczenia leza w web/lang/<jezyk>.json."""
import contextvars, json, os

LANG = contextvars.ContextVar("lang", default="pl")
_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "web", "lang")
_DICTS = {}


def languages():
    return ["pl"] + sorted(f[:-5] for f in os.listdir(_DIR) if f.endswith(".json"))


def _dict(lang):
    if lang not in _DICTS:
        try:
            with open(os.path.join(_DIR, lang + ".json"), encoding="utf-8") as f:
                _DICTS[lang] = json.load(f)
        except OSError:
            _DICTS[lang] = {}
    return _DICTS[lang]


def set_from_request(request):
    """Jezyk z ciasteczka mc_lang (ustawia je strona), w drugiej kolejnosci z Accept-Language."""
    lang = request.cookies.get("mc_lang")
    if not lang:
        accept = request.headers.get("Accept-Language", "")
        lang = "pl" if not accept or accept.lower().startswith("pl") else "en"
    LANG.set(lang if lang in languages() else "en")


def tr(text, /, **values):  # tekst tylko pozycyjnie: w wartosciach moze byc pole o nazwie text
    lang = LANG.get()
    out = _dict(lang).get(text, text) if lang != "pl" else text
    return out.format(**values) if values else out
