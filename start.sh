#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
echo "==> Starting AI-Based Campus Placement Management System"

if ! command -v python3 >/dev/null 2>&1; then
  echo "Error: python3 is required." >&2
  exit 1
fi

if [ ! -d "$ROOT_DIR/.venv" ]; then
  echo "==> Creating virtual environment (.venv)..."
  python3 -m venv "$ROOT_DIR/.venv"
fi

# shellcheck disable=SC1091
source "$ROOT_DIR/.venv/bin/activate"
echo "==> Installing/checking Python dependencies..."
pip install --quiet -r "$ROOT_DIR/backend/requirements.txt"

echo "==> Launching server at http://127.0.0.1:5000"
exec python "$ROOT_DIR/backend/run.py"
