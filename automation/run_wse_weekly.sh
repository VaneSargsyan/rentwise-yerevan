#!/bin/bash

set -euo pipefail
umask 077

cd "$HOME/Desktop/rentwise-yerevan"

export RENTWISE_WSE_AUTHORITY_DIR="$HOME/Documents/RentWise-Private/WSE-Education-Authority"

exec backend/venv/bin/python -B -m automation.run_wse_weekly
