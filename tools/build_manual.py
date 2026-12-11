"""Buduje z tools/help_src.py: web/help/{pl,en,news}.json (pomoc w programie) oraz docs/MANUAL.pl.md i docs/MANUAL.md.
Uruchom po zmianie tresci pomocy: python tools/build_manual.py"""
import json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "tools"))
import help_src as H


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print("zapisano", os.path.relpath(path, ROOT))


def slug(title):
    return re.sub(r"[^\w\- ]", "", title.lower()).strip().replace(" ", "-")


def md(body, titles):
    """Tresc pomocy jako Markdown: odnosniki [[id|tekst]] prowadza do naglowkow rozdzialow."""
    return re.sub(r"\[\[(\w+)\|([^\]]+)\]\]", lambda m: f"[{m.group(2)}](#{slug(titles[m.group(1)])})", body)


def main():
    pl = [{"id": i, "title": tp, "body": bp} for i, tp, te, bp, be in H.SECTIONS]
    en = [{"id": i, "title": te, "body": be} for i, tp, te, bp, be in H.SECTIONS]
    news = [{"version": v, "pl": p, "en": e} for v, p, e in H.NEWS]
    for name, data in (("pl", pl), ("en", en), ("news", news)):
        write(os.path.join(ROOT, "web", "help", name + ".json"), json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    for lang, data, title, intro, hnews in (
            ("pl", pl, "MeshCore PC: instrukcja", "Ta sama treść jest w programie, w zakładce **Pomoc**. [English version](MANUAL.md)", "Co nowego"),
            ("en", en, "MeshCore PC: manual", "The same content is in the program, in the **Help** tab. [Wersja polska](MANUAL.pl.md)", "What's new")):
        titles = {s["id"]: s["title"] for s in data}
        out = [f"# {title}", "", intro, ""]
        out += ["## " + s["title"] + "\n\n" + md(s["body"], titles) + "\n" for s in data]
        out.append(f"## {hnews}\n")
        for n in news:
            out.append(f"**{n['version']}**\n")
            out += ["- " + x for x in n[lang]] + [""]
        write(os.path.join(ROOT, "docs", "MANUAL.pl.md" if lang == "pl" else "MANUAL.md"), "\n".join(out))


if __name__ == "__main__":
    main()
