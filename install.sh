#!/usr/bin/env bash
# MeshCore PC: instalator dla Linuksa (Debian/Ubuntu i pochodne). / Linux installer (Debian/Ubuntu and derivatives).
#
#   ./install.sh                      zwykła instalacja w tym folderze (jak install.bat w Windowsie); start: ./start.sh
#   sudo ./install.sh --server        serwer: usługa systemd w tle, start razem z systemem, dostęp z sieci lokalnej z hasłem
#
# Opcje:  --server           usługa systemd `meshcore` (wymaga root; sam wywoła sudo)
#         --auto-update      (z --server) co 5 min pobiera nowe wersje z GitHuba, przy błędzie wraca do poprzedniej
#         --user NAZWA       (z --server) konto, na którym działa usługa (domyślnie właściciel folderu / użytkownik sudo)
#         --port N           port strony (domyślnie 8765)
#         --no-password      (z --server) nie pytaj o hasło do panelu (ustaw później: venv/bin/python server.py --set-password)
#         --yes              nie pytaj o potwierdzenie instalacji pakietów
#         --service NAZWA    nazwa usługi systemd (domyślnie meshcore; zmieniaj tylko przy kilku instalacjach)
#         --repo URL         adres repozytorium dla --auto-update (domyślnie oficjalne)
#         --remote TRYB      dostęp spoza sieci domowej: none | cloudflare | tailscale | both (bez opcji instalator zapyta; --yes = none)
#         --remote-only      tylko dodaj dostęp zdalny wskazany w --remote (bez pakietów, środowiska i usługi); do doinstalowania później
#         --remote-remove X  usuń dodatek dostępu zdalnego: cloudflare | tailscale | both (Tailscale jako program tylko, jeśli zainstalował go ten instalator)
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT"

case "${LC_ALL:-${LANG:-}}" in pl*) PL=1 ;; *) PL=0 ;; esac
m() { if [ "$PL" = 1 ]; then echo "$1"; else echo "${2:-$1}"; fi; }   # m "po polsku" "in English"
die() { echo "$(m 'BŁĄD' 'ERROR'): $(m "$1" "${2:-$1}")" >&2; exit 1; }
say() { echo "==> $(m "$1" "${2:-$1}")"; }

SERVER=0; AUTO=0; SVC_USER=""; PORT=""; ASK_PW=1; YES=0; REMOTE=""; REMOTE_ONLY=0; REMOTE_REMOVE=""
REPO="https://github.com/YeezyBuck/MeshCore-PC.git"
SERVICE="meshcore"
ARGS=("$@")
while [ $# -gt 0 ]; do
  case "$1" in
    --server) SERVER=1 ;;
    --auto-update) AUTO=1 ;;
    --user) SVC_USER="${2:-}"; shift ;;
    --port) PORT="${2:-}"; shift ;;
    --no-password) ASK_PW=0 ;;
    --yes|-y) YES=1 ;;
    --repo) REPO="${2:-}"; shift ;;
    --service) SERVICE="${2:-}"; shift ;;
    --remote) REMOTE="${2:-}"; shift ;;
    --remote-only) REMOTE_ONLY=1 ;;
    --remote-remove) REMOTE_REMOVE="${2:-}"; shift ;;
    -h|--help) sed -n '2,17p' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) die "nieznana opcja: $1" "unknown option: $1" ;;
  esac
  shift
done
[ "$AUTO" = 1 ] && [ "$SERVER" = 0 ] && die "--auto-update działa tylko z --server" "--auto-update needs --server"
[ -n "$PORT" ] && ! [[ "$PORT" =~ ^[0-9]+$ ]] && die "port musi być liczbą" "port must be a number"
case "$REMOTE" in ""|none|cloudflare|tailscale|both) ;; *) die "--remote: none, cloudflare, tailscale albo both" "--remote: none, cloudflare, tailscale or both" ;; esac
case "$REMOTE_REMOVE" in ""|cloudflare|tailscale|both) ;; *) die "--remote-remove: cloudflare, tailscale albo both" "--remote-remove: cloudflare, tailscale or both" ;; esac
[ "$(uname -s)" = Linux ] || die "ten instalator jest tylko dla Linuksa (w Windowsie: install.bat)" "Linux only (Windows: install.bat)"

# --- uprawnienia: --server potrzebuje roota; zwykła instalacja ma działać na koncie zwykłego użytkownika
if [ "$SERVER" = 1 ] && [ "$(id -u)" != 0 ]; then
  command -v sudo >/dev/null || die "tryb --server wymaga roota (uruchom jako root albo zainstaluj sudo)" "--server needs root (run as root or install sudo)"
  say "tryb serwerowy wymaga roota, uruchamiam przez sudo" "server mode needs root, re-running with sudo"
  exec sudo -E bash "$ROOT/install.sh" "${ARGS[@]}"
fi
if [ "$SERVER" = 0 ] && [ "$(id -u)" = 0 ]; then
  die "nie uruchamiaj zwykłej instalacji jako root (użyj --server albo konta zwykłego użytkownika)" "do not run the plain install as root (use --server or a normal user account)"
fi

# --- na jakim koncie działa program
if [ "$SERVER" = 1 ]; then
  if [ -z "$SVC_USER" ]; then
    if [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != root ]; then SVC_USER="$SUDO_USER"; else SVC_USER="$(stat -c %U "$ROOT")"; fi
  fi
  if [ "$SVC_USER" = root ]; then SVC_USER=meshcore; fi
  case "$ROOT" in *" "*) die "ścieżka z spacją nie jest obsługiwana w trybie serwerowym: $ROOT" "path with spaces is not supported in server mode: $ROOT" ;; esac
  if ! id "$SVC_USER" >/dev/null 2>&1; then
    say "tworzę konto systemowe $SVC_USER" "creating system account $SVC_USER"
    useradd --system --create-home --shell /usr/sbin/nologin "$SVC_USER"
  fi
  if [ "$(stat -c %U "$ROOT")" != "$SVC_USER" ]; then
    say "ustawiam właściciela folderu $ROOT na $SVC_USER" "setting owner of $ROOT to $SVC_USER"
    chown -R "$SVC_USER":"$(id -gn "$SVC_USER")" "$ROOT"
  fi
fi
run_as() { if [ "$SERVER" = 1 ]; then runuser -u "$SVC_USER" -- "$@"; else "$@"; fi; }
SUDO=""; [ "$(id -u)" != 0 ] && SUDO="sudo"
. "$ROOT/tools/linux/remote.sh"
if [ -n "$REMOTE_REMOVE" ]; then do_remote_remove "$REMOTE_REMOVE"; exit 0; fi   # tylko usuwanie dodatku dostępu zdalnego
if [ "$REMOTE_ONLY" = 1 ]; then do_remote_install; exit 0; fi                       # tylko doinstalowanie dostępu zdalnego

# --- pakiety systemowe
miss=()
command -v python3 >/dev/null 2>&1 || miss+=(python3)
python3 -c 'import venv, ensurepip' >/dev/null 2>&1 || miss+=(python3-venv)
command -v bluetoothctl >/dev/null 2>&1 || miss+=(bluez)
if [ "$AUTO" = 1 ]; then
  command -v git >/dev/null 2>&1 || miss+=(git)
  command -v curl >/dev/null 2>&1 || miss+=(curl)
fi
if [ "${#miss[@]}" -gt 0 ]; then
  command -v apt-get >/dev/null 2>&1 || die "brakuje pakietów: ${miss[*]} (zainstaluj je ręcznie; instalator zna tylko apt)" "missing packages: ${miss[*]} (install them manually; the installer only knows apt)"
  say "do zainstalowania: ${miss[*]}" "to install: ${miss[*]}"
  if [ "$YES" = 0 ] && [ -t 0 ]; then
    read -r -p "$(m 'Zainstalować teraz (apt)? [T/n] ' 'Install now (apt)? [Y/n] ')" a
    case "${a:-t}" in [nN]*) die "przerwano" "aborted" ;; esac
  fi
  [ -n "$SUDO" ] && ! command -v sudo >/dev/null && die "brak sudo: zainstaluj ręcznie: apt install ${miss[*]}" "no sudo: install manually: apt install ${miss[*]}"
  $SUDO apt-get update -qq
  $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "${miss[@]}"
fi
python3 -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || die "potrzebny Python 3.10 lub nowszy (jest $(python3 -V))" "Python 3.10+ required (found $(python3 -V))"

# --- środowisko Pythona
if [ ! -x venv/bin/python ]; then
  say "tworzę środowisko Pythona (venv)" "creating the Python environment (venv)"
  run_as python3 -m venv venv
fi
say "instaluję zależności (chwilę potrwa)" "installing dependencies (takes a moment)"
run_as venv/bin/pip install -q -r requirements.txt
chmod +x start.sh uninstall.sh 2>/dev/null || true
mkdir -p data
[ "$SERVER" = 1 ] && chown "$SVC_USER" data

# --- dostęp zdalny (opcjonalny): Cloudflare (tunel) i/albo Tailscale (prywatna sieć); funkcje w tools/linux/remote.sh
do_remote_install

# --- tryb zwykły: koniec
if [ "$SERVER" = 0 ]; then
  say "gotowe." "done."
  echo
  m "Start:  ./start.sh   (strona: http://127.0.0.1:${PORT:-8765})" "Start:  ./start.sh   (page: http://127.0.0.1:${PORT:-8765})"
  m "Parowanie radia z PIN-em: zakładka Urządzenia → „Paruj (PIN)” (Bluetooth musi być włączony: bluetoothctl power on)." \
    "Pairing the radio with a PIN: Devices tab → \"Pair (PIN)\" (Bluetooth must be on: bluetoothctl power on)."
  m "Dostęp z innych komputerów: zainstaluj z opcją --server (usługa w tle + hasło)." "Access from other computers: install with --server (background service + password)."
  [ -n "$PORT" ] && m "Port ${PORT}: uruchom jako  MESHCORE_PORT=$PORT ./start.sh" "Port ${PORT}: run as  MESHCORE_PORT=$PORT ./start.sh"
  exit 0
fi

# --- tryb serwerowy
if getent group bluetooth >/dev/null; then usermod -aG bluetooth "$SVC_USER" || true; fi
if systemctl list-unit-files bluetooth.service >/dev/null 2>&1; then systemctl enable --now bluetooth.service >/dev/null 2>&1 || true; fi

if [ "$ASK_PW" = 1 ] && ! grep -q '"pw_hash": "[0-9a-f]\+"' data/remote.json 2>/dev/null; then
  if [ -t 0 ]; then
    say "ustaw hasło do panelu (wymagane przy dostępie z sieci)" "set the panel password (required for network access)"
    run_as venv/bin/python server.py --set-password || say "hasła nie ustawiono; ustaw później: venv/bin/python server.py --set-password" "password not set; set it later: venv/bin/python server.py --set-password"
  else
    say "brak terminala: hasło ustaw później: venv/bin/python server.py --set-password" "no terminal: set the password later: venv/bin/python server.py --set-password"
  fi
fi

say "instaluję usługę systemd: $SERVICE" "installing systemd service: $SERVICE"
{
  echo "[Unit]"
  echo "Description=MeshCore PC"
  echo "After=network-online.target bluetooth.service"
  echo "Wants=bluetooth.service"
  echo
  echo "[Service]"
  echo "User=$SVC_USER"
  echo "WorkingDirectory=$ROOT"
  echo "Environment=MESHCORE_HOST=0.0.0.0"
  [ -n "$PORT" ] && echo "Environment=MESHCORE_PORT=$PORT"
  echo "ExecStart=$ROOT/venv/bin/python server.py"
  echo "Restart=on-failure"
  echo "RestartSec=10"
  echo
  echo "[Install]"
  echo "WantedBy=multi-user.target"
} > "/etc/systemd/system/$SERVICE.service"

if [ "$AUTO" = 1 ]; then
  say "włączam automatyczne aktualizacje (co 5 min)" "enabling automatic updates (every 5 min)"
  if [ ! -d .git ]; then
    say "to nie jest klon gita (np. z ZIP-a): podłączam repozytorium; pliki programu zostaną zastąpione wersją z GitHuba (data/ i venv/ bez zmian)" \
        "this is not a git clone (e.g. from a ZIP): linking the repository; program files will be replaced by the GitHub version (data/ and venv/ untouched)"
    run_as git init -q
  fi
  run_as git remote get-url origin >/dev/null 2>&1 || run_as git remote add origin "$REPO"
  run_as git fetch -q origin main || die "nie udało się pobrać gałęzi main z $(git remote get-url origin)" "could not fetch branch main from $(git remote get-url origin)"
  [ "$(git rev-parse HEAD 2>/dev/null || true)" = "$(git rev-parse origin/main)" ] || run_as git reset -q --hard origin/main
  chmod +x tools/linux/auto-update.sh install.sh start.sh uninstall.sh 2>/dev/null || true
  sed -e "s|^User=.*|User=$SVC_USER|" -e "s|/home/meshcore/meshcore|$ROOT|g" \
      -e "s|^\[Service\]|[Service]\nEnvironment=MESHCORE_SERVICE=$SERVICE\nEnvironment=MESHCORE_PORT=${PORT:-8765}|" tools/linux/meshcore-update.service > "/etc/systemd/system/$SERVICE-update.service"
  cp tools/linux/meshcore-update.timer "/etc/systemd/system/$SERVICE-update.timer"
  # skrypt aktualizacji restartuje usługę przez /usr/bin/systemctl; sudoers musi pasować do tej ścieżki
  echo "$SVC_USER ALL=(root) NOPASSWD: /usr/bin/systemctl restart $SERVICE" > "/etc/sudoers.d/$SERVICE-update.tmp"
  chmod 440 "/etc/sudoers.d/$SERVICE-update.tmp"
  if command -v visudo >/dev/null && ! visudo -cf "/etc/sudoers.d/$SERVICE-update.tmp" >/dev/null; then
    rm -f "/etc/sudoers.d/$SERVICE-update.tmp"; die "nieprawidłowy plik sudoers" "invalid sudoers file"
  fi
  mv "/etc/sudoers.d/$SERVICE-update.tmp" "/etc/sudoers.d/$SERVICE-update"
fi

systemctl daemon-reload
systemctl enable "$SERVICE.service" >/dev/null 2>&1
systemctl restart "$SERVICE.service"
[ "$AUTO" = 1 ] && systemctl enable --now "$SERVICE-update.timer" >/dev/null 2>&1

P="${PORT:-8765}"
ok=0
for _ in $(seq 1 20); do
  curl -fsS -m 3 -X POST -H 'Content-Type: application/json' -d '{}' "http://127.0.0.1:$P/api/auth_info" >/dev/null 2>&1 && { ok=1; break; }
  sleep 2
done
[ "$ok" = 1 ] || die "usługa nie wstała, sprawdź: journalctl -u $SERVICE -n 50" "the service did not start, check: journalctl -u $SERVICE -n 50"

say "gotowe: usługa działa i startuje razem z systemem." "done: the service is running and starts with the system."
echo
for ip in $(hostname -I 2>/dev/null); do case "$ip" in *:*) ;; *) echo "  http://$ip:$P" ;; esac; done
echo
m "Panel wymaga hasła z sieci lokalnej. Ustaw/zmień: sudo -u $SVC_USER $ROOT/venv/bin/python $ROOT/server.py --set-password" \
  "The panel needs a password from the LAN. Set/change: sudo -u $SVC_USER $ROOT/venv/bin/python $ROOT/server.py --set-password"
m "Radio sparujesz w panelu: Urządzenia → „Paruj (PIN)”. Logi: journalctl -u $SERVICE -f" \
  "Pair the radio in the panel: Devices → \"Pair (PIN)\". Logs: journalctl -u $SERVICE -f"
