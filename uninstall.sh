#!/usr/bin/env bash
# MeshCore PC: odinstalowanie na Linuksie. / Linux uninstall.
# Usuwa usługę systemd, timer aktualizacji, regułę sudoers i środowisko venv. Folder programu i dane (data/) zostają,
# chyba że podasz --purge-data. Nie usuwa konta ani pakietów systemowych.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
case "${LC_ALL:-${LANG:-}}" in pl*) PL=1 ;; *) PL=0 ;; esac
m() { if [ "$PL" = 1 ]; then echo "$1"; else echo "${2:-$1}"; fi; }
SERVICE=""; PURGE=0; YES=0
while [ $# -gt 0 ]; do case "$1" in --purge-data) PURGE=1 ;; --yes|-y) YES=1 ;; --service) SERVICE="${2:-}"; shift ;; esac; shift; done
# usługa tej instalacji: ta, której WorkingDirectory to ten folder (żeby nie ruszyć innej instalacji na tym samym komputerze)
if [ -z "$SERVICE" ]; then
  for f in /etc/systemd/system/*.service; do
    [ -f "$f" ] && grep -qx "WorkingDirectory=$ROOT" "$f" && grep -q "server.py" "$f" && { SERVICE="$(basename "$f" .service)"; break; }
  done
fi

if [ "$(id -u)" != 0 ] && [ -n "$SERVICE" ]; then
  command -v sudo >/dev/null || { m "potrzebny root, aby usunąć usługę" "root is needed to remove the service" >&2; exit 1; }
  exec sudo -E bash "$ROOT/uninstall.sh" --service "$SERVICE" $([ "$PURGE" = 1 ] && echo --purge-data) $([ "$YES" = 1 ] && echo --yes)
fi

if [ "$YES" = 0 ] && [ -t 0 ]; then
  read -r -p "$(m "Odinstalować MeshCore PC z $ROOT$([ "$PURGE" = 1 ] && echo ' RAZEM Z DANYMI (wiadomości, konfiguracja)') ? [t/N] " "Uninstall MeshCore PC from $ROOT$([ "$PURGE" = 1 ] && echo ' INCLUDING DATA (messages, config)') ? [y/N] ")" a
  case "${a:-n}" in [tTyY]*) ;; *) m "Przerwano." "Aborted."; exit 1 ;; esac
fi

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
m "Folder programu możesz usunąć ręcznie." "You can delete the program folder by hand."
