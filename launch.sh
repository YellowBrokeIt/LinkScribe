#!/usr/bin/env bash
# Start/reuse this local installation and open the desktop browser.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
if [ ! -x .venv/bin/python ]; then
  echo "LinkScribe is not installed here. Run bash start_linux.sh first." >&2
  exit 1
fi
exec .venv/bin/python desktop_launcher.py
