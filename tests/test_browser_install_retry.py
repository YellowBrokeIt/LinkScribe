"""Exercise the Ubuntu browser setup shell with controlled pip outcomes."""
import os
from pathlib import Path
import subprocess
import sys

import pytest
import yaml


@pytest.mark.skipif(sys.platform == "win32", reason="Ubuntu workflow uses Bash")
@pytest.mark.parametrize("first,second,expected,attempts", [
    ("ok", "ok", 0, 1),
    ("incomplete", "ok", 0, 2),
    ("incomplete", "incomplete", 17, 2),
    ("incomplete", "resolution", 23, 2),
    ("resolution", "ok", 23, 1),
    ("ok", "browser-failure", 31, 1),
])
def test_browser_install_retry(tmp_path, first, second, expected, attempts):
    path = Path(__file__).parents[1] / ".github/workflows/browser-qa.yml"
    steps = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]["real-browser"]["steps"]
    setup = next(s["run"] for s in steps if s.get("name") == "Install app and browser dependencies")
    python = tmp_path / "python"
    python.write_text('''#!/bin/bash
set -eu
printf '%s\\n' "$*" >> "$CALL_LOG"
if [[ "$1 $2 ${3:-}" == '-m pip install' ]]; then
  count=$(grep -c '^-m pip install' "$CALL_LOG")
  mode=$FIRST
  if [[ "$count" == 2 ]]; then mode=$SECOND; fi
  case "$mode" in
    incomplete) echo "ERROR: Could not install packages due to an OSError: ('Connection broken: IncompleteRead(304960 bytes read, 7205 more expected)', IncompleteRead(304960 bytes read, 7205 more expected))" >&2; exit 17 ;;
    resolution) echo 'ERROR: ResolutionImpossible' >&2; exit 23 ;;
  esac
elif [[ "$1 $2" == '-m playwright' && "$SECOND" == browser-failure ]]; then
  exit 31
fi
''', encoding="utf-8")
    python.chmod(0o755)
    for name in ("dpkg-query", "sleep", "sudo"):
        command = tmp_path / name
        command.write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
        command.chmod(0o755)
    log = tmp_path / "calls"
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}",
           "CALL_LOG": str(log), "FIRST": first, "SECOND": second, "TMPDIR": str(tmp_path)}
    result = subprocess.run(["bash", "-eo", "pipefail", "-c", setup], env=env,
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == expected, result.stdout + result.stderr
    calls = log.read_text(encoding="utf-8").splitlines()
    pip = [call for call in calls if call.startswith("-m pip install")]
    assert pip == ["-m pip install -r requirements.txt playwright==1.57.0 pytest"] + (
        ["-m pip install --no-cache-dir -r requirements.txt playwright==1.57.0 pytest"] if attempts == 2 else [])
    if first == "incomplete":
        assert "IncompleteRead(304960 bytes read, 7205 more expected)" in result.stdout + result.stderr
    if expected == 0:
        assert "-m playwright install --with-deps chromium" in calls
        assert "-m pytest -q -rs tests/test_qa_browser_direct_flite.py" in calls
    elif expected != 31:
        assert not any(call.startswith("-m playwright") for call in calls)
    assert not list(tmp_path.glob("linkscribe-pip.*"))
