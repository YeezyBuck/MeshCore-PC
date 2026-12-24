#!/usr/bin/env bash
# MeshCore PC: ręczny start w terminalu (Linux). Na serwerze program działa jako usługa: systemctl status meshcore
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
if [ ! -x venv/bin/python ]; then
  echo "MeshCore PC nie jest jeszcze zainstalowany / is not installed yet. Run ./install.sh"
  exit 1
fi
OPEN=""
[ -n "${DISPLAY:-}${WAYLAND_DISPLAY:-}" ] && OPEN="--open"
exec venv/bin/python server.py $OPEN "$@"
