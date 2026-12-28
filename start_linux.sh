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
  (
    if ! flock -w 120 9; then
      echo "Another LinkScribe installation or startup holds the lock, or locking failed. Retry after it finishes." >&2
      exit 1
    fi
    if [ ! -x .venv/bin/python ]; then
      python3 -m venv .venv
    fi
    .venv/bin/python -m pip install -r requirements.txt
  ) 9>>.startup.lock
  # The subshell closes FD 9 before the launcher acquires its own lock.
fi
exec .venv/bin/python desktop_launcher.py --foreground-no-browser
