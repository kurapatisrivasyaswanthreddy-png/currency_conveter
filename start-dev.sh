#!/usr/bin/env bash
# GlobeTax: start backend + frontend on Ubuntu / Linux / macOS.
# Usage (from the globetax folder):   bash start-dev.sh
# First run installs everything; later runs just start the servers.
# Ctrl+C stops both servers.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"

# --- Backend setup ---------------------------------------------------------
if [ ! -x "$ROOT/backend/.venv/bin/python" ]; then
  echo "Creating Python virtual environment..."
  python3 -m venv "$ROOT/backend/.venv"
  "$ROOT/backend/.venv/bin/pip" install --upgrade pip
  "$ROOT/backend/.venv/bin/pip" install -r "$ROOT/backend/requirements-dev.txt"
fi

# --- Frontend setup --------------------------------------------------------
if [ ! -d "$ROOT/frontend/node_modules" ]; then
  echo "Installing frontend packages..."
  (cd "$ROOT/frontend" && npm install)
fi

# --- Start both; stop the backend when this script exits --------------------
echo "Starting backend on http://127.0.0.1:8000 ..."
(cd "$ROOT/backend" && .venv/bin/python -m uvicorn app.main:app --reload --port 8000) &
BACKEND_PID=$!
trap 'kill $BACKEND_PID 2>/dev/null || true' EXIT

echo "Starting frontend. Open http://localhost:5173 in your browser (Ctrl+C stops both)."
cd "$ROOT/frontend" && npm run dev
