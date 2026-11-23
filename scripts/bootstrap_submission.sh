#!/usr/bin/env bash
# Run from the extracted repository root. Dependencies only; no data or DB startup.
set -euo pipefail
PYTHON_BIN="${RENTWISE_BOOTSTRAP_PYTHON:-python3}"
"$PYTHON_BIN" -c 'import sys; assert sys.version_info[:2] == (3,9), "This pinned handoff is tested with Python 3.9; review pins before changing Python minor version"'
node -e 'const [a,b]=process.versions.node.split(".").map(Number); if(!((a===20&&b>=19)||(a===22&&b>=12)||a>=23))throw Error("Need Node ^20.19.0 or >=22.12.0")'
test ! -e backend/venv || { echo 'Refusing existing backend/venv'; exit 1; }
test ! -e frontend/node_modules || { echo 'Refusing existing frontend/node_modules'; exit 1; }
"$PYTHON_BIN" -m venv backend/venv
backend/venv/bin/python -m pip install --disable-pip-version-check --index-url https://pypi.org/simple -r backend/requirements.txt
npm --prefix frontend ci --ignore-scripts --no-audit --no-fund
echo 'Dependencies installed. No data access, journals, servers or models started.'
