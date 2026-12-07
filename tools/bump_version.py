"""Ustawia VERSION na 1.0.<numer nastepnego commitu>. Uruchom tuz przed commitem (numer = liczba commitow + 1)."""
import pathlib, subprocess
root = pathlib.Path(__file__).resolve().parent.parent
n = int(subprocess.check_output(["git", "rev-list", "--count", "HEAD"], cwd=root, text=True).strip()) + 1
(root / "VERSION").write_text("1.0.%d\n" % n, encoding="utf-8", newline="\n")
print("VERSION = 1.0.%d" % n)
