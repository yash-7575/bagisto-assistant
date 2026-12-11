#!/usr/bin/env bash
# Start the CoSDL Python service on :8001.
#
# Idempotent: the virtualenv is created and populated only on first run.
# Python 3.12 is required — torch and faiss-cpu have no wheels for 3.14 yet.
set -euo pipefail

cd "$(dirname "$0")"

PYTHON_BIN="${COSDL_PYTHON:-python3.12}"
VENV=".venv"

if [ ! -d "$VENV" ]; then
    echo "==> creating $VENV with $PYTHON_BIN"
    uv venv --python "$PYTHON_BIN" "$VENV"
    # shellcheck disable=SC1091
    source "$VENV/bin/activate"
    echo "==> installing requirements"
    uv pip install -r requirements.txt
else
    # shellcheck disable=SC1091
    source "$VENV/bin/activate"
fi

if [ -f .env ]; then
    set -a
    # shellcheck disable=SC1091
    source .env
    set +a
fi

PORT="${COSDL_PORT:-8001}"

echo "==> CoSDL service on http://127.0.0.1:${PORT}"
exec uvicorn api.main:app --host 127.0.0.1 --port "$PORT" "$@"
