#!/bin/bash

set -e
umask 077

cd "$(dirname "$0")"

export RENTWISE_WSE_AUTHORITY_DIR="$HOME/Documents/RentWise-Private/WSE-Education-Authority"

exec backend/venv/bin/python -B -m uvicorn \
  backend.app.unified:create_unified_app \
  --factory \
  --host 127.0.0.1 \
  --port 8000 \
  --no-proxy-headers \
  --no-access-log
