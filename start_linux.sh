#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ -e bundle-manifest.json ] || [ -L bundle-manifest.json ]; then
  # The extracted offline bundle must not resolve or upgrade dependencies online.
  if [ ! -x .venv/bin/python ]; then
    echo "Offline bundle not installed. Run distribution/linux_bundle.py install with the matching system Python first." >&2
    exit 1
  fi
else
  if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
  fi
  .venv/bin/python -m pip install -r requirements.txt
fi
exec .venv/bin/python desktop_launcher.py --foreground-no-browser
