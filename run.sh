#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
if [[ ! -x .venv/bin/python ]]; then echo "Run ./install.sh first"; exit 1; fi
if [[ "${1:-}" == "--classic" ]]; then shift; exec .venv/bin/python app.py "$@"; fi
exec .venv/bin/python webui.py "$@"
