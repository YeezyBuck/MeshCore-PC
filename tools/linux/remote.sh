#!/usr/bin/env bash
# MeshCore PC: wspólne funkcje dostępu zdalnego dla install.sh i uninstall.sh (Cloudflare i/albo Tailscale). Wczytywany przez `.` / sourced.
# Wymaga od wywołującego: ROOT, m(), say(), run_as(), SUDO, YES, SERVER, SVC_USER (gdy SERVER=1), REMOTE, REMOTE_ONLY.
# Zasada: nic tu nie otwiera dostępu z zewnątrz; włączenie jest w panelu (zakładka Dostęp zdalny), a wejście wymaga hasła.
# Znaczniki data/.installed_by_meshcore.<narzędzie> mówią, że to MY zainstalowaliśmy dane narzędzie, więc tylko wtedy wolno je odinstalować.

mark_installed() { run_as mkdir -p data && run_as touch "data/.installed_by_meshcore.$1"; }
is_marked() { [ -f "data/.installed_by_meshcore.$1" ]; }
unmark() { run_as rm -f "data/.installed_by_meshcore.$1"; }

ask_remote() {
  echo
  m "Dostęp zdalny (spoza sieci domowej), opcjonalnie:" "Remote access (from outside the home network), optional:"
  m "  1) nie potrzebuję (tylko sieć lokalna)          [domyślnie]" "  1) not needed (local network only)          [default]"
  m "  2) Cloudflare (tunel pod adresem https)" "  2) Cloudflare (tunnel at an https address)"
  m "  3) Tailscale (prywatna sieć, bez publicznego adresu)" "  3) Tailscale (private network, no public address)"
  m "  4) oba" "  4) both"
  read -r -p "> [1-4] " a
  case "${a:-1}" in 2) REMOTE=cloudflare ;; 3) REMOTE=tailscale ;; 4) REMOTE=both ;; *) REMOTE=none ;; esac
}

confirm() { [ "$YES" = 1 ] || [ ! -t 0 ] || { read -r -p "$(m "$1 [T/n] " "${2:-$1} [Y/n] ")" a; case "${a:-t}" in [nN]*) return 1 ;; esac; }; return 0; }

ensure_curl() {
  command -v curl >/dev/null 2>&1 && return 0
  command -v apt-get >/dev/null 2>&1 || return 1
  $SUDO apt-get update -qq && $SUDO env DEBIAN_FRONTEND=noninteractive apt-get install -y -qq curl
}

install_cloudflared() {
  if [ -x bin/cloudflared ] || command -v cloudflared >/dev/null 2>&1; then say "cloudflared już jest" "cloudflared is already there"; return 0; fi
  case "$(uname -m)" in x86_64|amd64) arch=amd64 ;; aarch64|arm64) arch=arm64 ;; arm*) arch=arm ;; *) say "brak wersji cloudflared dla $(uname -m): pobierz ręcznie do folderu bin" "no cloudflared build for $(uname -m): download it into the bin folder manually"; return 0 ;; esac
  ensure_curl || { say "brak curl: pobierz cloudflared ręcznie do folderu bin" "no curl: download cloudflared into the bin folder manually"; return 0; }
  say "pobieram cloudflared ($arch) z oficjalnych wydań Cloudflare" "downloading cloudflared ($arch) from the official Cloudflare releases"
  run_as mkdir -p bin
  if run_as curl -fsSL -o bin/cloudflared.part "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-$arch" \
     && run_as chmod +x bin/cloudflared.part && run_as bin/cloudflared.part --version >/dev/null 2>&1; then
    run_as mv bin/cloudflared.part bin/cloudflared
    mark_installed cloudflared
  else
    run_as rm -f bin/cloudflared.part
    say "nie udało się pobrać cloudflared: pobierz ręcznie do folderu bin" "could not download cloudflared: download it into the bin folder manually"
  fi
}

install_tailscale() {
  op_user="$(id -un)"; [ "$SERVER" = 1 ] && op_user="$SVC_USER"
  if ! command -v tailscale >/dev/null 2>&1; then
    ensure_curl || { say "brak curl: zainstaluj Tailscale ręcznie (https://tailscale.com/download)" "no curl: install Tailscale manually (https://tailscale.com/download)"; return 0; }
    say "Tailscale: pobiorę i uruchomię oficjalny skrypt instalacyjny https://tailscale.com/install.sh jako root" "Tailscale: I will download and run the official install script https://tailscale.com/install.sh as root"
    confirm "Kontynuować?" "Continue?" || { say "pominięto Tailscale" "skipped Tailscale"; return 0; }
    curl -fsSL https://tailscale.com/install.sh | $SUDO sh || { say "instalacja Tailscale nie powiodła się: zrób to ręcznie (https://tailscale.com/download)" "Tailscale install failed: do it manually (https://tailscale.com/download)"; return 0; }
    mark_installed tailscale   # to my go zainstalowaliśmy: tylko wtedy wolno go później odinstalować
  fi
  # operator: konto programu może wywoływać `tailscale serve` (HTTPS w sieci Tailscale) bez roota
  if tailscale status >/dev/null 2>&1; then
    $SUDO tailscale set --operator="$op_user" >/dev/null 2>&1 || true
  elif [ "$YES" = 0 ] && [ -t 0 ]; then
    say "logowanie do Tailscale: otwórz wypisany niżej link w przeglądarce" "Tailscale sign-in: open the link printed below in a browser"
    $SUDO tailscale up --operator="$op_user" || say "logowanie nie dokończone: później uruchom  sudo tailscale up --operator=$op_user" "sign-in not finished: later run  sudo tailscale up --operator=$op_user"
  else
    say "zaloguj to urządzenie do Tailscale:  sudo tailscale up --operator=$op_user" "sign this device in to Tailscale:  sudo tailscale up --operator=$op_user"
  fi
}

do_remote_install() {
  if [ -z "$REMOTE" ]; then
    if [ "$YES" = 0 ] && [ -t 0 ]; then ask_remote; else REMOTE=none; fi
  fi
  case "$REMOTE" in cloudflare|both) install_cloudflared ;; esac
  case "$REMOTE" in tailscale|both) install_tailscale ;; esac
  if [ "$REMOTE" != none ]; then
    m "Dostęp zdalny włączysz w panelu: zakładka Dostęp zdalny (najpierw ustaw hasło). Do tego czasu nic nie jest wystawione na zewnątrz." \
      "Turn remote access on in the panel: Remote access tab (set a password first). Until then nothing is exposed."
  elif [ "${REMOTE_ONLY:-0}" = 1 ]; then
    m "Nic do zrobienia." "Nothing to do."
  fi
}

# ---- usuwanie
json_edit() {  # json_edit PLIK KLUCZ WARTOSC_JSON: zmienia jedno pole w pliku JSON (zachowuje resztę i właściciela pliku)
  [ -f "$1" ] || return 0
  python3 - "$1" "$2" "$3" <<'PY' || true
import json, sys
p, k, v = sys.argv[1], sys.argv[2], json.loads(sys.argv[3])
j = json.load(open(p, encoding="utf-8"))
j[k] = v
json.dump(j, open(p, "w", encoding="utf-8"), indent=1)
PY
}

remove_cloudflared() {
  json_edit data/remote.json token '""'
  run_as rm -f bin/cloudflared bin/cloudflared.part
  unmark cloudflared
  say "cloudflared usunięty z folderu programu, zapisany token tunelu wyczyszczony (jeśli cloudflared jest też w systemie, zostaje)" \
      "cloudflared removed from the program folder, the saved tunnel token cleared (a cloudflared installed on the system stays)"
}

remove_tailscale() {
  json_edit data/remote.json ts_allow false
  if command -v tailscale >/dev/null 2>&1; then $SUDO tailscale serve --https=443 off >/dev/null 2>&1 || true; fi
  if is_marked tailscale && command -v tailscale >/dev/null 2>&1; then
    if confirm "Tailscale zainstalował ten instalator. Odinstalować program Tailscale z tego komputera?" "This installer installed Tailscale. Uninstall the Tailscale program from this computer?"; then
      $SUDO tailscale logout >/dev/null 2>&1 || true
      if command -v apt-get >/dev/null 2>&1 && $SUDO env DEBIAN_FRONTEND=noninteractive apt-get remove -y -qq tailscale; then
        unmark tailscale
        say "Tailscale odinstalowany; dostęp przez Tailscale w programie wyłączony" "Tailscale uninstalled; access through Tailscale turned off in the program"
      else
        say "nie udało się odinstalować Tailscale: zrób to ręcznie (sudo apt remove tailscale)" "could not uninstall Tailscale: do it manually (sudo apt remove tailscale)"
      fi
    else
      say "Tailscale zostaje na komputerze; dostęp przez niego w programie wyłączony" "Tailscale stays on the computer; access through it turned off in the program"
    fi
  else
    say "Tailscale był na tym komputerze wcześniej (albo już go nie ma): nie odinstalowuję programu, tylko odłączyłem go od MeshCore (dostęp wyłączony, HTTPS serve zdjęty)" \
        "Tailscale was on this computer before (or is already gone): I do not uninstall the program, I only disconnected it from MeshCore (access off, HTTPS serve removed)"
  fi
}

do_remote_remove() {  # do_remote_remove cloudflare|tailscale|both
  case "$1" in cloudflare|both) remove_cloudflared ;; esac
  case "$1" in tailscale|both) remove_tailscale ;; esac
}
