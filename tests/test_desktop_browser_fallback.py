"""A failed desktop opener must not hide a usable alternative."""
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

import desktop_launcher as launcher

URL = "http://127.0.0.1:8765"


@pytest.mark.skipif(os.name == "nt", reason="POSIX executable fixtures")
@pytest.mark.parametrize("first", ["exit", "missing-interpreter", "success", "running"])
def test_real_opener_process_fallback(tmp_path, monkeypatch, capsys, first):
    log = tmp_path / "calls"
    monkeypatch.setenv("LINKSCRIBE_OPENER_LOG", str(log))
    monkeypatch.setattr(launcher, "sys", SimpleNamespace(platform="linux", stderr=sys.stderr))
    chrome = tmp_path / "google-chrome"
    xdg = tmp_path / "xdg-open"
    body = 'printf "%s:%s\\n" "chrome" "$1" >> "$LINKSCRIBE_OPENER_LOG"\n'
    tails = {"exit": "exit 7\n", "success": "exit 0\n", "running": "/bin/sleep 1\n"}
    chrome.write_text("#!/does-not-exist\n" if first == "missing-interpreter" else "#!/bin/sh\n" + body + tails[first])
    xdg.write_text('#!/bin/sh\nprintf "%s:%s\\n" "xdg" "$1" >> "$LINKSCRIBE_OPENER_LOG"\n')
    for path in (chrome, xdg):
        path.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    original = subprocess.Popen
    children = []
    def spawn(*args, **kwargs):
        child = original(*args, **kwargs)
        children.append(child)
        return child
    monkeypatch.setattr(launcher.subprocess, "Popen", spawn)
    launcher.open_browser(URL)
    for child in children:
        child.wait(timeout=5)
    expected = {"exit": [f"chrome:{URL}", f"xdg:{URL}"],
                "missing-interpreter": [f"xdg:{URL}"],
                "success": [f"chrome:{URL}"], "running": [f"chrome:{URL}"]}
    assert log.read_text().splitlines() == expected[first]
    assert not capsys.readouterr().err


@pytest.mark.parametrize("platform", ["linux", "darwin"])
def test_all_failed_openers_report_manual_url(monkeypatch, capsys, platform):
    monkeypatch.setattr(launcher, "sys", SimpleNamespace(platform=platform, stderr=sys.stderr))
    monkeypatch.setattr(launcher.shutil, "which", lambda name: "/fake/" + name)
    calls = []
    def spawn(args, **kwargs):
        calls.append(args[0])
        return SimpleNamespace(wait=lambda timeout: 1)
    monkeypatch.setattr(launcher.subprocess, "Popen", spawn)
    launcher.open_browser(URL)
    expected = (["/fake/open"] if platform == "darwin" else []) + ["/fake/google-chrome", "/fake/xdg-open"]
    if platform == "linux":
        expected += ["/fake/chromium", "/fake/chromium-browser", "/fake/firefox"]
    assert calls == expected
    assert f"Open {URL} manually." in capsys.readouterr().err


def test_duplicate_executable_is_not_launched_twice(monkeypatch):
    monkeypatch.setattr(launcher, "sys", SimpleNamespace(platform="linux", stderr=sys.stderr))
    monkeypatch.setattr(launcher.shutil, "which", lambda _: "/fake/opener")
    calls = []
    def spawn(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(wait=lambda timeout: 1)
    monkeypatch.setattr(launcher.subprocess, "Popen", spawn)
    launcher.open_browser(URL)
    assert calls == [["/fake/opener", URL]]
