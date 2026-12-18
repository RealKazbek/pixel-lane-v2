#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
API_PORT=8002
WEB_PORT=3002
PID_DIR="/tmp/pixel-lane-v2-pids"
mkdir -p "$PID_DIR"

start_services() {
  echo "Starting Pixel Lane V2 SUMO API on :$API_PORT and Web on :$WEB_PORT..."
  if ! lsof -i ":$API_PORT" >/dev/null 2>&1; then
    (cd "$ROOT_DIR" && PYTHONPATH=. nohup .venv/bin/uvicorn services.api.app.main:app --host 127.0.0.1 --port "$API_PORT" > "$PID_DIR/api.log" 2>&1 & echo $! > "$PID_DIR/api.pid")
  fi
  if ! lsof -i ":$WEB_PORT" >/dev/null 2>&1; then
    (cd "$ROOT_DIR/apps/web" && NEXT_PUBLIC_API_URL="http://127.0.0.1:$API_PORT" nohup npm run start -- -p "$WEB_PORT" > "$PID_DIR/web.log" 2>&1 & echo $! > "$PID_DIR/web.pid")
  fi
  echo "API: http://127.0.0.1:$API_PORT"
  echo "Web: http://localhost:$WEB_PORT"
}

stop_services() {
  for name in api web; do
    if [[ -f "$PID_DIR/$name.pid" ]]; then
      kill "$(cat "$PID_DIR/$name.pid")" 2>/dev/null || true
      rm -f "$PID_DIR/$name.pid"
    fi
  done
  echo "Stopped Pixel Lane V2 services."
}

status_services() {
  curl -s "http://127.0.0.1:$API_PORT/api/v1/health" || echo "API: down"
  echo ""
  lsof -i ":$WEB_PORT" >/dev/null 2>&1 && echo "Web (:$WEB_PORT): up" || echo "Web (:$WEB_PORT): down"
}

run_tests() {
  (cd "$ROOT_DIR/services/simulation" && ../../.venv/bin/pytest -q)
  (cd "$ROOT_DIR/services/api" && PYTHONPATH=. ../../.venv/bin/pytest -q)
}

case "${1:-status}" in
  start) start_services ;;
  stop) stop_services ;;
  restart) stop_services; sleep 1; start_services ;;
  status) status_services ;;
  test) run_tests ;;
  *) echo "Usage: $0 {start|stop|restart|status|test}"; exit 1 ;;
esac
