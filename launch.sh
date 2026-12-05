#!/usr/bin/env bash
# Start/reuse this local installation and open the desktop browser.
set -euo pipefail
cd "$(dirname "$(readlink -f "$0")")"
if [ ! -x .venv/bin/python ]; then
  if [ -e bundle-manifest.json ] || [ -L bundle-manifest.json ]; then
    echo "Offline bundle not installed. Run distribution/linux_bundle.py install with the matching system Python first." >&2
  else
    echo "LinkScribe is not installed here. Run bash start_linux.sh first." >&2
  fi
  exit 1
fi
exec .venv/bin/python desktop_launcher.py
