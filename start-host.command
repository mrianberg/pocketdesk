#!/usr/bin/env bash
# PocketDesk host launcher for macOS and Linux.
# Double-click it (macOS) or run ./start-host.command in a terminal.
cd "$(dirname "$0")" || exit 1

PY=python3
command -v "$PY" >/dev/null 2>&1 || PY=python
command -v "$PY" >/dev/null 2>&1 || { echo "Python 3 is required. Install it from https://www.python.org/downloads/"; read -r _; exit 1; }

if [ ! -d .venv ]; then
  echo "First-time setup: creating a local environment..."
  "$PY" -m venv .venv || { echo "Could not create a virtual environment."; read -r _; exit 1; }
fi
# shellcheck disable=SC1091
. .venv/bin/activate

echo "Checking dependencies..."
python -m pip install -q --upgrade pip >/dev/null 2>&1
python -m pip install -q -r requirements.txt || { echo "Dependency install failed."; read -r _; exit 1; }

echo
python host.py "$@"
echo
echo "PocketDesk host stopped. Press Enter to close."
read -r _
