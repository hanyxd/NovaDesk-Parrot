#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$(realpath "$0")")"
python_bin="${PYTHON_BIN:-python3}"
"$python_bin" -c 'import tkinter' || { echo "Install python3-tk first (Parrot: sudo apt install python3-tk python3-venv)"; exit 1; }
"$python_bin" -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements.txt
if [[ "${1:-}" == "--voice" ]]; then
  .venv/bin/python -m pip install -r requirements-voice.txt
  .venv/bin/python setup_voice.py
fi
mkdir -p "$HOME/.local/share/applications"
cat > "$HOME/.local/share/applications/novadesk-parrot.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=NovaDesk Parrot
Comment=Bilingual voice and research desk
Exec="$PWD/run.sh"
Icon=$PWD/icon.svg
Terminal=false
Categories=Utility;Education;
EOF
echo "Ready: search NovaDesk Parrot in your application launcher."
