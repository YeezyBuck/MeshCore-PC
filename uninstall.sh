#!/usr/bin/env bash
# MeshCore PC: odinstalowanie na Linuksie. / Linux uninstall.
# Usuwa usługę systemd, timer aktualizacji, regułę sudoers i środowisko venv. Folder programu i dane (data/) zostają,
# chyba że podasz --purge-data. Nie usuwa konta ani pakietów systemowych.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case "${LC_ALL:-${LANG:-}}" in pl*) PL=1 ;; *) PL=0 ;; esac
m() { if [ "$PL" = 1 ]; then echo "$1"; else echo "${2:-$1}"; fi; }
SERVICE=""; PURGE=0; YES=0; REMOTE_REMOVE=""
while [ $# -gt 0 ]; do case "$1" in --purge-data) PURGE=1 ;; --yes|-y) YES=1 ;; --service) SERVICE="${2:-}"; shift ;; --remote-remove) REMOTE_REMOVE="${2:-}"; shift ;; esac; shift; done
case "$REMOTE_REMOVE" in ""|none|cloudflare|tailscale|both) ;; *) m "--remote-remove: none, cloudflare, tailscale albo both" "--remote-remove: none, cloudflare, tailscale or both" >&2; exit 1 ;; esac
# usługa tej instalacji: ta, której WorkingDirectory to ten folder (żeby nie ruszyć innej instalacji na tym samym komputerze)
if [ -z "$SERVICE" ]; then
  for f in /etc/systemd/system/*.service; do
    [ -f "$f" ] && grep -qx "WorkingDirectory=$ROOT" "$f" && grep -q "server.py" "$f" && { SERVICE="$(basename "$f" .service)"; break; }
  done
fi

if [ "$(id -u)" != 0 ] && [ -n "$SERVICE" ]; then
  command -v sudo >/dev/null || { m "potrzebny root, aby usunąć usługę" "root is needed to remove the service" >&2; exit 1; }
  exec sudo -E bash "$ROOT/uninstall.sh" --service "$SERVICE" $([ "$PURGE" = 1 ] && echo --purge-data) $([ "$YES" = 1 ] && echo --yes) $([ -n "$REMOTE_REMOVE" ] && echo --remote-remove "$REMOTE_REMOVE")
fi

if [ "$YES" = 0 ] && [ -t 0 ]; then
  read -r -p "$(m "Odinstalować MeshCore PC z $ROOT$([ "$PURGE" = 1 ] && echo ' RAZEM Z DANYMI (wiadomości, konfiguracja)') ? [t/N] " "Uninstall MeshCore PC from $ROOT$([ "$PURGE" = 1 ] && echo ' INCLUDING DATA (messages, config)') ? [y/N] ")" a
  case "${a:-n}" in [tTyY]*) ;; *) m "Przerwano." "Aborted."; exit 1 ;; esac
fi

# dostęp zdalny dodany przez MeshCore (cloudflared w bin/, Tailscale): zapytaj, co z nim zrobić (przed usunięciem plików, bo trzeba data/ i bin/)
say() { echo "==> $(m "$1" "${2:-$1}")"; }
run_as() { "$@"; }   # odinstalowanie działa jako root (usługa) albo jako właściciel folderu: bez zmiany konta
SUDO=""; [ "$(id -u)" != 0 ] && SUDO="sudo"
SERVER=0; SVC_USER=""; REMOTE=""; REMOTE_ONLY=0
cd "$ROOT"
. "$ROOT/tools/linux/remote.sh"
if [ -z "$REMOTE_REMOVE" ] && [ "$YES" = 0 ] && [ -t 0 ] && { [ -x bin/cloudflared ] || is_marked tailscale || is_marked cloudflared; }; then
  echo
  m "Dostęp zdalny dodany przez MeshCore. Co z nim zrobić?" "Remote access added by MeshCore. What to do with it?"
  m "  1) zostawić                                     [domyślnie]" "  1) leave it                                     [default]"
  m "  2) usunąć cloudflared (i wyczyścić token tunelu)" "  2) remove cloudflared (and clear the tunnel token)"
  m "  3) odłączyć Tailscale od MeshCore (program Tailscale usunę tylko, jeśli zainstalował go nasz instalator)" "  3) disconnect Tailscale from MeshCore (I remove the Tailscale program only if our installer installed it)"
  m "  4) oba" "  4) both"
  read -r -p "> [1-4] " a
  case "${a:-1}" in 2) REMOTE_REMOVE=cloudflare ;; 3) REMOTE_REMOVE=tailscale ;; 4) REMOTE_REMOVE=both ;; esac
fi
[ -n "$REMOTE_REMOVE" ] && [ "$REMOTE_REMOVE" != none ] && do_remote_remove "$REMOTE_REMOVE"

if [ "$(id -u)" = 0 ] && [ -n "$SERVICE" ]; then
  for u in "$SERVICE-update.timer" "$SERVICE-update.service" "$SERVICE.service"; do
    systemctl disable --now "$u" >/dev/null 2>&1 || true
    rm -f "/etc/systemd/system/$u"
  done
  rm -f "/etc/sudoers.d/$SERVICE-update"
  systemctl daemon-reload || true
  m "Usunięto usługę i timer aktualizacji." "Service and update timer removed."
fi
rm -rf "$ROOT/venv"
m "Usunięto środowisko venv." "venv removed."
if [ "$PURGE" = 1 ]; then
  rm -rf "$ROOT/data"
  m "Usunięto dane (data/)." "Data (data/) removed."
else
  m "Dane zostały w $ROOT/data (skasujesz je z opcją --purge-data albo ręcznie)." "Your data stays in $ROOT/data (remove with --purge-data or by hand)."
fi
m "Dostęp zdalny (jeśli go wybrałeś w instalatorze): cloudflared jest w bin/ i zniknie z folderem programu; program Tailscale zostaje w systemie, jeśli nie wybrałeś jego usunięcia (ręcznie: sudo apt remove tailscale)." \
  "Remote access (if you chose it in the installer): cloudflared lives in bin/ and goes with the program folder; the Tailscale program stays on the system unless you chose to remove it (by hand: sudo apt remove tailscale)."
m "Folder programu możesz usunąć ręcznie." "You can delete the program folder by hand."
