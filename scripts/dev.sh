#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND="$ROOT/ecoquest/backend"
FRONTEND="$ROOT/ecoquest/frontend-react"
PORT="${PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-5173}"
VENV_DIR="$BACKEND/.venv"

if [ ! -f "$ROOT/.env" ]; then
  cp "$ROOT/.env.example" "$ROOT/.env"
  echo "Created .env from template."
fi

if ! lsof -i ":$PORT" >/dev/null 2>&1; then
  BACKEND_PORT="$PORT"
else
  BACKEND_PORT=8001
  echo "Port $PORT in use; backend will use $BACKEND_PORT"
fi

if [ ! -d "$VENV_DIR" ]; then
  python3 -m venv "$VENV_DIR"
fi

source "$VENV_DIR/bin/activate"
pip install -q -r "$BACKEND/requirements.txt"

if [ ! -d "$FRONTEND/node_modules" ]; then
  npm install --prefix "$FRONTEND"
fi

echo ""
echo "Starting EcoQuest..."
echo "  Backend:  http://localhost:$BACKEND_PORT"
echo "  Frontend: http://localhost:$FRONTEND_PORT"
echo ""

cd "$BACKEND"
set -a && source "$ROOT/.env" && set +a
uvicorn app.main:app --reload --port "$BACKEND_PORT" --host 0.0.0.0 &
BACKEND_PID=$!

cd "$FRONTEND"
VITE_API_URL="http://localhost:$BACKEND_PORT" npm run dev -- --host 0.0.0.0 --port "$FRONTEND_PORT" &
FRONTEND_PID=$!

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null" EXIT
wait
