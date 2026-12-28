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
  # Match desktop_launcher.py's flock on the same persistent inode. Keep
  # environment creation and pip out of competing setup/startup operations.
  if ! command -v flock >/dev/null 2>&1; then
    echo "Source installation requires flock (util-linux). Install it before retrying." >&2
    exit 1
  fi
  exec 9>>.startup.lock
  if ! flock -w 120 9; then
    echo "Another LinkScribe installation or startup holds the lock, or locking failed. Retry after it finishes." >&2
    exit 1
  fi
  # Reuse a ready installation without modifying packages underneath it.
  # Refusal is the only result that permits installing dependencies.
  probe_python=python3
  if [ -x .venv/bin/python ]; then
    probe_python=.venv/bin/python
  fi
  if "$probe_python" -c '
from pathlib import Path
import sys
from desktop_launcher import LauncherError, probe
try:
    sys.exit(0 if probe(Path.cwd()) else 3)
except LauncherError as exc:
    print(exc, file=sys.stderr)
    sys.exit(1)
'; then
    echo "LinkScribe is ready at http://127.0.0.1:8765"
    echo "Reusing the existing server; this launcher will not stop it."
    exit 0
  else
    status=$?
    if [ "$status" -ne 3 ]; then
      exit "$status"
    fi
  fi
  if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
  fi
  .venv/bin/python -m pip install -r requirements.txt
  # Close FD 9 before the launcher acquires its own lock.
  exec 9>&-
fi
exec .venv/bin/python desktop_launcher.py --foreground-no-browser
