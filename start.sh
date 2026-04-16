#!/bin/zsh
set -euo pipefail

ROOT="/Users/aravindhan.ramak/Developer/FY 2026/Warehouse images"
APP_DIR="$ROOT/industrial-react-ui"
PUBLIC_DIR="$APP_DIR/public"
DATA_DIR="$PUBLIC_DIR/data"
ASSETS_DIR="$PUBLIC_DIR/assets"
HOST="127.0.0.1"
PORT=""
BACKEND_PORT="8787"
LMSTUDIO_PORT="8791"
TEAMS_NOTIFIER_PORT="5001"
TEAMS_NOTIFIER_DIR="/Users/aravindhan.ramak/Developer/CODEX_Apr 2026/teams_notifier"

if ! command -v npm >/dev/null 2>&1; then
  for CANDIDATE in /opt/homebrew/bin/npm /usr/local/bin/npm "$HOME/.npm-global/bin/npm"; do
    if [ -x "$CANDIDATE" ]; then
      export PATH="$(dirname "$CANDIDATE"):$PATH"
      break
    fi
  done
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "npm was not found in PATH."
  echo "If Node is installed, try running this manually:"
  echo "  export PATH=/opt/homebrew/bin:\$PATH"
  echo "  ./start.sh"
  exit 1
fi

find_open_port() {
  local candidate
  for candidate in 4173 4174 4175 4176 4177 4178 4179 4180; do
    if ! lsof -nP -iTCP:"$candidate" -sTCP:LISTEN >/dev/null 2>&1; then
      echo "$candidate"
      return 0
    fi
  done
  return 1
}

stop_listener_on_port() {
  local port="$1"
  local pids
  pids="$(lsof -tiTCP:"$port" -sTCP:LISTEN 2>/dev/null || true)"
  if [ -n "$pids" ]; then
    echo "Stopping existing process on port $port"
    kill $pids >/dev/null 2>&1 || true
    sleep 1
  fi
}

PORT="$(find_open_port)" || {
  echo "Could not find an open port between 4173 and 4180."
  echo "Please close an existing local server and try again."
  exit 1
}

echo "Preparing industrial React UI..."
mkdir -p "$DATA_DIR" "$ASSETS_DIR"

echo "Syncing JSON exports..."
cp "$ROOT/cam1_box_inspection_output.json" "$DATA_DIR/" 2>/dev/null || true
cp "$ROOT/cam2_conveyor_monitoring_output.json" "$DATA_DIR/" 2>/dev/null || true
cp "$ROOT/picker_performance_output.json" "$DATA_DIR/" 2>/dev/null || true
cp "$ROOT/combined_live_review_output.json" "$DATA_DIR/" 2>/dev/null || true

echo "Syncing image assets..."
rsync -a --delete --prune-empty-dirs \
  --include '*/' \
  --include '*.jpg' \
  --include '*.png' \
  --exclude '*' \
  "$ROOT/output" "$ASSETS_DIR/"

cd "$APP_DIR"

if [ ! -d node_modules ]; then
  echo "Installing dependencies..."
  npm install
fi

stop_listener_on_port "$BACKEND_PORT"
stop_listener_on_port "$LMSTUDIO_PORT"
stop_listener_on_port "$TEAMS_NOTIFIER_PORT"

echo "Starting OpenClaw backend at http://$HOST:$BACKEND_PORT"
python3 "$ROOT/openclaw_service.py" >"$ROOT/output/openclaw_service.log" 2>&1 &
BACKEND_PID=$!
trap 'kill $BACKEND_PID >/dev/null 2>&1 || true' EXIT

echo "Starting LM Studio pipeline backend at http://$HOST:$LMSTUDIO_PORT"
python3 "$ROOT/lmstudio_pipeline_service.py" >"$ROOT/output/lmstudio_pipeline_service.log" 2>&1 &
LMSTUDIO_PID=$!
trap 'kill $BACKEND_PID >/dev/null 2>&1 || true; kill $LMSTUDIO_PID >/dev/null 2>&1 || true' EXIT

echo "Starting Teams notifier at http://$HOST:$TEAMS_NOTIFIER_PORT"
(
  cd "$TEAMS_NOTIFIER_DIR" &&
  python3 app.py >"$ROOT/output/teams_notifier.log" 2>&1
) &
TEAMS_PID=$!
trap 'kill $BACKEND_PID >/dev/null 2>&1 || true; kill $LMSTUDIO_PID >/dev/null 2>&1 || true; kill $TEAMS_PID >/dev/null 2>&1 || true' EXIT

echo ""
echo "Starting industrial UI at http://$HOST:$PORT"
echo "Press Ctrl+C to stop."
echo ""

npm run dev -- --host "$HOST" --port "$PORT" --strictPort
