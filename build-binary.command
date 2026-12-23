#!/usr/bin/env bash
# Builds the standalone PocketDesk-Host binary on macOS or Linux.
# macOS: double-click (or right-click -> Open the first time). Linux: run it in a terminal.
# Needs Python 3.8+ (macOS: https://www.python.org/downloads/ ; Linux: your package manager).
cd "$(dirname "$0")" || exit 1

PY=python3
command -v "$PY" >/dev/null 2>&1 || PY=python
command -v "$PY" >/dev/null 2>&1 || { echo "Python 3 is required."; read -r _; exit 1; }

echo "Installing build tools (first run may take a minute)..."
"$PY" -m pip install --upgrade pip -q
"$PY" -m pip install -r requirements.txt pyinstaller -q || { echo "Install failed."; read -r _; exit 1; }

echo "Building..."
"$PY" -m PyInstaller --clean -y pocketdesk.spec || { echo "Build failed."; read -r _; exit 1; }

echo
echo "============================================================"
echo "  Done.  Your program is:   dist/PocketDesk-Host"
echo "  Run it from a terminal:   ./dist/PocketDesk-Host"
echo "  The other person only needs viewer.html."
echo "============================================================"
# keep the window open when double-clicked on macOS
[ -t 0 ] && { echo "Press Enter to close."; read -r _; }
