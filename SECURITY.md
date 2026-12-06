# Security / Bezpieczeństwo

## 🇬🇧 English

**What is sensitive.** Everything private lives in `data/` (ignored by git): configuration, message history,
receive log, backups (a backup may contain the **private key**, i.e. the whole identity of the device), the remote
access password hash, TOTP secret and tunnel token. Do not attach files from `data/` to issues or pull requests.

**Network.** The server listens on `127.0.0.1` only and has **no login for local access**: anyone who can run
programs on your computer can use it. Do not expose it with port forwarding or a reverse proxy. A proxy that does
not add the usual forwarding headers would be treated as local.

**Remote access** is off until you start it from the app. Requests coming through the Cloudflare tunnel need a
password (min. 12 characters, scrypt hash) and optionally TOTP, are rate limited, and some operations are always
blocked. Prefer TOTP, the safe mode, and for a permanent address add Cloudflare Access in front.

**Installer.** `install.bat` (Windows) downloads only: Python from python.org (pinned SHA256 and Python Software Foundation signature checked) or
via `winget`, libraries from PyPI (`requirements.txt`), and, if you ask, `cloudflared` from GitHub (SHA256 from the release and Cloudflare signature checked).
It needs no administrator rights and writes only to the install folder, your Start menu/desktop shortcuts and the `HKCU\Software\MeshCore-PC` registry keys.

**Reporting.** Please report vulnerabilities privately through the repository's *Security → Report a vulnerability*
page instead of a public issue.

## 🇵🇱 Po polsku

**Co jest wrażliwe.** Wszystko prywatne leży w `data/` (git to pomija): konfiguracja, historia wiadomości,
dziennik odbioru, kopie zapasowe (kopia może zawierać **klucz prywatny**, czyli całą tożsamość urządzenia),
skrót hasła zdalnego, sekret TOTP i token tunelu. Nie dołączaj plików z `data/` do zgłoszeń ani pull requestów.

**Sieć.** Serwer słucha tylko na `127.0.0.1` i **lokalnie nie wymaga logowania**: kto może uruchamiać programy
na twoim komputerze, może go używać. Nie wystawiaj go przekierowaniem portów ani przez reverse proxy. Proxy,
które nie dodaje typowych nagłówków przekazywania, byłoby traktowane jak dostęp lokalny.

**Dostęp zdalny** jest wyłączony, dopóki nie uruchomisz go z aplikacji. Żądania z tunelu Cloudflare wymagają
hasła (min. 12 znaków, skrót scrypt) i opcjonalnie TOTP, mają limit prób, a część operacji jest zawsze
zablokowana. Włącz TOTP i tryb bezpieczny, a przy stałym adresie dodaj Cloudflare Access.

**Instalator.** `install.bat` (Windows) pobiera wyłącznie: Pythona z python.org (sprawdza przypiętą sumę SHA256 i podpis Python Software Foundation)
albo przez `winget`, biblioteki z PyPI (`requirements.txt`) oraz, na twoją prośbę, `cloudflared` z GitHuba (sprawdza sumę SHA256 z wydania i podpis Cloudflare).
Nie wymaga praw administratora i zapisuje tylko w folderze instalacji, w skrótach menu Start/pulpitu i w kluczach rejestru `HKCU\Software\MeshCore-PC`.

**Zgłaszanie.** Luki zgłaszaj prywatnie przez *Security → Report a vulnerability* w repozytorium, nie publicznie.
