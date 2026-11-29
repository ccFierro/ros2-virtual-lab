#!/usr/bin/env bash
set -euo pipefail
HOST="${1:-127.0.0.1}"
PORT="${2:-8765}"
if timeout 3 bash -c 'echo > /dev/tcp/$1/$2' _ "$HOST" "$PORT" 2>/dev/null; then
  echo "WebSocket TCP accesible en $HOST:$PORT"
else
  echo "No se pudo conectar a $HOST:$PORT" >&2
  exit 1
fi
