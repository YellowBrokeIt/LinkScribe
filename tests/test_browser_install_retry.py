"""Exercise the Ubuntu browser setup shell with controlled pip and APT outcomes."""
import os
from pathlib import Path
import shlex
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
    ("ok", "deps-failure", 100, 1),
    ("ok", "missing-source", 1, 1),
    ("ok", "flite-missing", 0, 1),
    ("ok", "flite-update-failure", 100, 1),
    ("ok", "flite-install-failure", 100, 1),
])
def test_browser_install_retry(tmp_path, first, second, expected, attempts):
    path = Path(__file__).parents[1] / ".github/workflows/browser-qa.yml"
    steps = yaml.safe_load(path.read_text(encoding="utf-8"))["jobs"]["real-browser"]["steps"]
    setup = next(s["run"] for s in steps if s.get("name") == "Install app and browser dependencies")
    source = tmp_path / "Ubuntu signed.sources"
    if second != "missing-source":
        source.write_text("fixture only", encoding="utf-8")
    original = "ubuntu_sources=/etc/apt/sources.list.d/ubuntu.sources"
    assert setup.count(original) == 1
    setup = setup.replace(original, "ubuntu_sources=" + shlex.quote(str(source)))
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
elif [[ "$1 $2 ${3:-}" == '-m playwright install-deps' ]]; then
  [[ -n "${APT_CONFIG:-}" && -r "$APT_CONFIG" ]]
  cat "$APT_CONFIG" > "$CONFIG_LOG"
  if [[ "$SECOND" == deps-failure ]]; then exit 100; fi
elif [[ "$1 $2 ${3:-}" == '-m playwright install' && "$SECOND" == browser-failure ]]; then
  exit 31
elif [[ "$1" == '-c' && "$SECOND" == flite-* ]]; then
  exit 1
fi
''', encoding="utf-8")
    python.chmod(0o755)
    for name in ("dpkg-query", "sleep"):
        command = tmp_path / name
        command.write_text("#!/bin/bash\nexit 0\n", encoding="utf-8")
        command.chmod(0o755)
    sudo = tmp_path / "sudo"
    sudo.write_text('''#!/bin/bash
set -eu
if [[ "$1" == env ]]; then
  exec "$@"
fi
printf 'sudo' >> "$CALL_LOG"
printf '|%s' "$@" >> "$CALL_LOG"
printf '\\n' >> "$CALL_LOG"
if [[ "$SECOND" == flite-update-failure && "${@: -1}" == update ]]; then exit 100; fi
if [[ "$SECOND" == flite-install-failure && "${@: -1}" == libflite1 ]]; then exit 100; fi
''', encoding="utf-8")
    sudo.chmod(0o755)
    log = tmp_path / "calls"
    config_log = tmp_path / "apt-config-observed"
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}",
           "CALL_LOG": str(log), "CONFIG_LOG": str(config_log), "FIRST": first,
           "SECOND": second, "TMPDIR": str(tmp_path)}
    result = subprocess.run(["bash", "-eo", "pipefail", "-c", setup], env=env,
                            capture_output=True, text=True, timeout=15)
    assert result.returncode == expected, result.stdout + result.stderr
    calls = log.read_text(encoding="utf-8").splitlines()
    pip = [call for call in calls if call.startswith("-m pip install")]
    assert pip == ["-m pip install -r requirements.txt playwright==1.57.0 pytest"] + (
        ["-m pip install --no-cache-dir -r requirements.txt playwright==1.57.0 pytest"] if attempts == 2 else [])
    if first == "incomplete":
        assert "IncompleteRead(304960 bytes read, 7205 more expected)" in result.stdout + result.stderr
    deps = "-m playwright install-deps chromium"
    browser = "-m playwright install chromium"
    native_test = "-m pytest -q -rs tests/test_qa_browser_direct_flite.py"
    if expected == 0 or second in ("browser-failure", "deps-failure", "flite-update-failure", "flite-install-failure"):
        assert deps in calls
        assert config_log.read_text(encoding="utf-8") == (
            f'Dir::Etc::sourcelist "{source}";\nDir::Etc::sourceparts "-";\n')
        if second == "deps-failure":
            assert browser not in calls
        else:
            assert calls.index(deps) < calls.index(browser)
    else:
        assert not any(call.startswith("-m playwright") for call in calls)
    if second.startswith("flite-"):
        apt = f"sudo|apt-get|-o|Dir::Etc::sourcelist={source}|-o|Dir::Etc::sourceparts=-"
        update = apt + "|update"
        install = apt + "|install|-y|--no-install-recommends|-o|Acquire::Retries=2|libflite1"
        assert [c for c in calls if c.startswith("sudo|")] == ([update] if second == "flite-update-failure" else [update, install])
    else:
        assert not any(c.startswith("sudo|") for c in calls)
    assert (native_test in calls) is (expected == 0)
    assert not list(tmp_path.glob("linkscribe-pip.*"))
    assert not list(tmp_path.glob("linkscribe-apt.*"))
