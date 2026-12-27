# Security / Bezpieczeństwo

## 🇬🇧 English

**What is sensitive.** Everything private lives in `data/` (ignored by git): configuration, message history,
receive log, backups (a backup may contain the **private key**, i.e. the whole identity of the device), the remote
access password hash, TOTP secret and tunnel token. Do not attach files from `data/` to issues or pull requests.

**Network.** By default the server listens on `127.0.0.1` only and has **no login for local access**: anyone who can run
programs on your computer can use it. Do not expose it with port forwarding or a reverse proxy. A proxy that does
not add the usual forwarding headers would be treated as local.

**Local network (server mode).** `MESHCORE_HOST=0.0.0.0` (or `"host"` in `config.json`, or `sudo ./install.sh --server`)
makes the server listen on the network. Every connection that does not come from the computer itself then needs the login
(password, min. 12 characters); with no password set it is refused. Only `MESHCORE_LAN_OPEN=1` turns the login off, deliberately
and not recommended. Traffic on the local network is plain HTTP: use it only on a network you trust, and for anything else use the
Cloudflare tunnel (HTTPS) or a VPN such as Tailscale. On a Linux server the installer creates a systemd service that runs as an
ordinary user (not root), and `--auto-update` adds a timer that pulls the `main` branch of the repository and rolls back when the new
version does not start; it can restart only the `meshcore` service through a narrow `sudoers` rule.

**Remote access** is off until you start it from the app. Requests coming through the Cloudflare tunnel need a
password (min. 12 characters, scrypt hash) and optionally TOTP, are rate limited, and some operations are always
blocked. Prefer TOTP, the safe mode, and for a permanent address add Cloudflare Access in front.

**Tailscale** is a second, optional way in (a private WireGuard network, no public address). Installing it opens nothing: access
through Tailscale is off until you tick *allow access through Tailscale* in the Remote access tab, and it needs the same password.
The program tells the source of a request by the socket address (the Tailscale range 100.64.0.0/10 and fd7a:115c:a1e0::/48) or by
the headers `tailscale serve` adds; headers can only make a request stricter, never looser. Such requests get the same
restrictions as the tunnel (blocked operations, safe mode), never the full access of the local network. Over plain HTTP by
Tailscale address the session cookie is not marked Secure (the browser would not store it); `tailscale serve` (HTTPS) is
preferred. The installers can install Tailscale (`--remote tailscale` on Linux with the official script run as root after you
confirm, `-Remote tailscale` on Windows through `winget` with Windows asking for administrator approval).
The Remote access tab can also install and remove `cloudflared` (download of the official release into `bin/`, SHA256 from the release and, on
Windows, the Cloudflare signature checked; no administrator rights) and, on Windows, install Tailscale through `winget`; these operations,
like the whole tab, are blocked over any remote access. A marker file in `data/` records what MeshCore installed itself: only that is ever
uninstalled (the Tailscale program asks for confirmation, and a Tailscale you had before is only disconnected, never removed).

**Installers.** `install.sh` (Linux) installs packages with `apt` (python3, python3-venv, bluez, optionally git and curl), libraries from PyPI,
and in `--server` mode writes the systemd unit, a `sudoers` rule (only with `--auto-update`) and a service account if needed; it needs root only for `--server`.
`install.bat` (Windows) downloads only: Python from python.org (pinned SHA256 and Python Software Foundation signature checked) or
via `winget`, libraries from PyPI (`requirements.txt`), and, if you ask, `cloudflared` from GitHub (SHA256 from the release and Cloudflare signature checked).
It needs no administrator rights and writes only to the install folder, your Start menu/desktop shortcuts and the `HKCU\Software\MeshCore-PC` registry keys.

**Reporting.** Please report vulnerabilities privately through the repository's *Security → Report a vulnerability*
page instead of a public issue.

## 🇵🇱 Po polsku

**Co jest wrażliwe.** Wszystko prywatne leży w `data/` (git to pomija): konfiguracja, historia wiadomości,
dziennik odbioru, kopie zapasowe (kopia może zawierać **klucz prywatny**, czyli całą tożsamość urządzenia),
skrót hasła zdalnego, sekret TOTP i token tunelu. Nie dołączaj plików z `data/` do zgłoszeń ani pull requestów.

**Sieć.** Domyślnie serwer słucha tylko na `127.0.0.1` i **lokalnie nie wymaga logowania**: kto może uruchamiać programy
na twoim komputerze, może go używać. Nie wystawiaj go przekierowaniem portów ani przez reverse proxy. Proxy,
które nie dodaje typowych nagłówków przekazywania, byłoby traktowane jak dostęp lokalny.

**Sieć lokalna (tryb serwerowy).** `MESHCORE_HOST=0.0.0.0` (albo `"host"` w `config.json`, albo `sudo ./install.sh --server`)
sprawia, że serwer słucha w sieci. Każde połączenie, które nie pochodzi z samego komputera, wymaga wtedy logowania
(hasło, min. 12 znaków); bez ustawionego hasła jest odrzucane. Tylko `MESHCORE_LAN_OPEN=1` wyłącza logowanie, świadomie
i nie jest to zalecane. Ruch w sieci lokalnej to zwykłe HTTP: używaj tylko w zaufanej sieci, a w innych przypadkach tunelu Cloudflare (HTTPS)
albo VPN, np. Tailscale. Na serwerze z Linuksem instalator tworzy usługę systemd działającą na zwykłym koncie (nie root),
a `--auto-update` dodaje timer, który pobiera gałąź `main` repozytorium i cofa zmiany, gdy nowa wersja nie wstanie;
może zrestartować tylko usługę `meshcore` przez wąską regułę `sudoers`.

**Dostęp zdalny** jest wyłączony, dopóki nie uruchomisz go z aplikacji. Żądania z tunelu Cloudflare wymagają
hasła (min. 12 znaków, skrót scrypt) i opcjonalnie TOTP, mają limit prób, a część operacji jest zawsze
zablokowana. Włącz TOTP i tryb bezpieczny, a przy stałym adresie dodaj Cloudflare Access.

**Tailscale** to drugi, opcjonalny sposób wejścia (prywatna sieć WireGuard, bez publicznego adresu). Sama instalacja niczego nie
otwiera: dostęp przez Tailscale jest wyłączony, dopóki nie zaznaczysz *pozwól na dostęp przez Tailscale* na karcie Dostęp zdalny,
i wymaga tego samego hasła. Program rozpoznaje źródło żądania po adresie gniazda (zakres Tailscale 100.64.0.0/10 i fd7a:115c:a1e0::/48)
albo po nagłówkach, które dodaje `tailscale serve`; nagłówki mogą tylko zaostrzyć traktowanie żądania, nigdy je złagodzić. Takie
żądania mają te same ograniczenia co tunel (zablokowane operacje, tryb bezpieczny), nigdy pełny dostęp sieci lokalnej. Przy zwykłym
HTTP po adresie Tailscale ciasteczko sesji nie ma znacznika Secure (przeglądarka by go nie zapisała); lepiej użyć `tailscale serve`
(HTTPS). Instalatory potrafią zainstalować Tailscale (`--remote tailscale` na Linuksie: oficjalny skrypt uruchamiany jako root po
twoim potwierdzeniu; `-Remote tailscale` w Windowsie: przez `winget`, a Windows prosi o zgodę administratora).
Karta Dostęp zdalny potrafi też zainstalować i usunąć `cloudflared` (pobranie oficjalnego wydania do `bin/`, z sumą SHA256 z wydania i, w Windowsie,
podpisem Cloudflare; bez uprawnień administratora) oraz, w Windowsie, zainstalować Tailscale przez `winget`; te operacje, jak cała karta, są zablokowane
przy każdym dostępie zdalnym. Plik-znacznik w `data/` zapisuje, co MeshCore zainstalował sam: tylko to wolno odinstalować (program Tailscale po
potwierdzeniu, a Tailscale, który miałeś wcześniej, jest tylko odłączany, nigdy usuwany).

**Instalatory.** `install.sh` (Linux) instaluje pakiety przez `apt` (python3, python3-venv, bluez, opcjonalnie git i curl), biblioteki z PyPI,
a w trybie `--server` zapisuje jednostkę systemd, regułę `sudoers` (tylko z `--auto-update`) i w razie potrzeby konto usługi; root jest potrzebny tylko dla `--server`.
`install.bat` (Windows) pobiera wyłącznie: Pythona z python.org (sprawdza przypiętą sumę SHA256 i podpis Python Software Foundation)
albo przez `winget`, biblioteki z PyPI (`requirements.txt`) oraz, na twoją prośbę, `cloudflared` z GitHuba (sprawdza sumę SHA256 z wydania i podpis Cloudflare).
Nie wymaga praw administratora i zapisuje tylko w folderze instalacji, w skrótach menu Start/pulpitu i w kluczach rejestru `HKCU\Software\MeshCore-PC`.

**Zgłaszanie.** Luki zgłaszaj prywatnie przez *Security → Report a vulnerability* w repozytorium, nie publicznie.
