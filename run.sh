#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
if [[ ! -x .venv/bin/python ]]; then echo "Run ./install.sh first"; exit 1; fi
exec .venv/bin/python app.py "$@"
