#!/usr/bin/env bash
# Starts the console API (127.0.0.1:8787; GET endpoints and the Testbed run start, D-067) and the web console (Vite dev or preview,
# 127.0.0.1 only; /v1 is proxied to the API, so the browser stays same-origin). Ctrl+C stops both.
# Usage: tools/console/serve.sh dev|preview      (make console-web / make console)
# WEB_PORT overrides the web port (dev 5173, preview 4173) when another program already uses it.
set -euo pipefail

MODE="${1:-dev}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
NODE_BIN="$ROOT/.tools/node/bin"
PY="$ROOT/.venv/bin/python"
API_PORT=8787
case "$MODE" in
  dev) PORT="${WEB_PORT:-5173}"; VITE_ARGS=(--port "$PORT") ;;
  preview) PORT="${WEB_PORT:-4173}"; VITE_ARGS=(preview --port "$PORT") ;;
  *) echo "usage: $0 dev|preview" >&2; exit 2 ;;
esac

[[ -x "$NODE_BIN/node" ]] || { echo "Node.js missing: run make tools" >&2; exit 1; }
[[ -x "$PY" ]] || { echo "missing $PY: see make venv-check" >&2; exit 1; }
port_busy() { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }
if port_busy "$PORT"; then
  echo "port $PORT on 127.0.0.1 is already in use by another program; rerun with WEB_PORT=<free port>" >&2
  exit 1
fi

API_PID=""
if port_busy "$API_PORT"; then
  echo "console API already listening on 127.0.0.1:$API_PORT (reusing it)"
else
  (cd "$ROOT" && exec "$PY" -m uvicorn console.api.app:app --host 127.0.0.1 --port "$API_PORT" --log-level warning) &
  API_PID=$!
fi
cleanup() { [[ -n "$API_PID" ]] && kill "$API_PID" 2>/dev/null || true; }
trap cleanup EXIT INT TERM

for _ in $(seq 1 50); do port_busy "$API_PORT" && break; sleep 0.2; done
port_busy "$API_PORT" || { echo "console API did not start on 127.0.0.1:$API_PORT" >&2; exit 1; }

echo
echo "GrayBench console: http://127.0.0.1:$PORT/   (API http://127.0.0.1:$API_PORT/; Ctrl+C stops both — a testbed run already started keeps running and cleans up by itself)"
echo
cd "$ROOT/console/web"
PATH="$NODE_BIN:$PATH" "$NODE_BIN/npx" --no-install vite "${VITE_ARGS[@]}" --strictPort
