#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"

export HF_HUB_OFFLINE=1
if [[ -d "$PWD/models/fastembed" ]]; then
  export FASTEMBED_CACHE_PATH="${FASTEMBED_CACHE_PATH:-$PWD/models/fastembed}"
fi

venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 9000 &
backend_pid=$!
(cd frontend && exec npm run dev -- --hostname 127.0.0.1 --port 3000) &
frontend_pid=$!
trap 'kill "$backend_pid" "$frontend_pid" 2>/dev/null || true' EXIT
wait -n "$backend_pid" "$frontend_pid"
