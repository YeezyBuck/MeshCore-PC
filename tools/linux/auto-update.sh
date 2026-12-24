#!/usr/bin/env bash
# Automatyczna aktualizacja MeshCore PC na serwerze z Linuksem.
# Co kilka minut (timer systemd) sprawdza gałąź main na GitHubie; gdy jest nowa wersja: pobiera ją, instaluje zależności
# (tylko gdy zmienił się requirements.txt), restartuje usługę i sprawdza, czy wstała. Gdy nie wstała, wraca do poprzedniej
# wersji i zapamiętuje felerny commit, żeby go nie próbować w kółko. Dane (data/) i środowisko (venv/) nie są ruszane.
set -u
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT" || exit 1
SERVICE="${MESHCORE_SERVICE:-meshcore}"
HEALTH="${MESHCORE_HEALTH_URL:-http://127.0.0.1:${MESHCORE_PORT:-8765}/api/auth_info}"
BAD="${MESHCORE_BAD_FILE:-$HOME/.meshcore-bad-commit}"
log() { echo "[auto-update] $*"; }
healthy() { for _ in $(seq 1 20); do curl -fsS -m 3 -X POST -H 'Content-Type: application/json' -d '{}' "$HEALTH" >/dev/null 2>&1 && return 0; sleep 3; done; return 1; }

git fetch -q origin main || { log "brak połączenia z GitHubem, spróbuję później"; exit 0; }
OLD=$(git rev-parse HEAD); NEW=$(git rev-parse origin/main)
[ "$OLD" = "$NEW" ] && exit 0
[ -f "$BAD" ] && [ "$(cat "$BAD")" = "$NEW" ] && exit 0   # ten commit już raz nie wstał
log "nowa wersja: ${OLD:0:7} -> ${NEW:0:7}"
OLD_REQ=$(git show "$OLD:requirements.txt" 2>/dev/null | sha256sum)
git reset -q --hard "$NEW" || { log "nie udało się zaktualizować kodu"; exit 1; }
if [ "$(git show "$NEW:requirements.txt" | sha256sum)" != "$OLD_REQ" ]; then
  log "zmieniły się zależności, instaluję"
  venv/bin/pip install -q -r requirements.txt || log "UWAGA: pip zgłosił błąd"
fi
sudo /usr/bin/systemctl restart "$SERVICE"
if healthy; then log "OK, działa wersja $(cat VERSION)"; rm -f "$BAD"; exit 0; fi
log "usługa nie wstała po aktualizacji, wracam do ${OLD:0:7}"
echo "$NEW" > "$BAD"
git reset -q --hard "$OLD"
venv/bin/pip install -q -r requirements.txt
sudo /usr/bin/systemctl restart "$SERVICE"
healthy && log "wrócono do poprzedniej wersji" || log "UWAGA: usługa nie działa, sprawdź: journalctl -u $SERVICE"
exit 1
