"""Desktop browser dispatch, independent of optional speech dependencies."""
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

import desktop_launcher as launcher

URL = "http://127.0.0.1:8765"


@pytest.mark.parametrize("platform,available,expected", [
    ("darwin", {"open": "/usr/bin/open"}, "/usr/bin/open"),
    ("darwin", {"open": "/usr/bin/open", "google-chrome": "/fake/chrome"}, "/usr/bin/open"),
    ("darwin", {"google-chrome": "/fake/chrome"}, "/fake/chrome"),
    ("linux", {"google-chrome": "/fake/chrome", "xdg-open": "/fake/xdg"}, "/fake/chrome"),
    ("linux", {"xdg-open": "/fake/xdg"}, "/fake/xdg"),
])
def test_platform_browser_dispatch(monkeypatch, platform, available, expected):
    monkeypatch.setattr(launcher, "sys", SimpleNamespace(platform=platform, stderr=sys.stderr))
    monkeypatch.setattr(launcher.shutil, "which", available.get)
    calls = []
    def spawn(*a, **k):
        calls.append((a, k))
        return SimpleNamespace(wait=lambda timeout: 0)
    monkeypatch.setattr(launcher.subprocess, "Popen", spawn)
    launcher.open_browser(URL)
    assert calls == [(([expected, URL],), dict(stdin=subprocess.DEVNULL,
                      stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                      start_new_session=True))]


def test_windows_keeps_native_opener(monkeypatch):
    calls = []
    monkeypatch.setattr(launcher, "sys", SimpleNamespace(platform="win32"))
    monkeypatch.setattr(launcher.os, "startfile", calls.append, raising=False)
    monkeypatch.setattr(launcher.shutil, "which", lambda _: pytest.fail("unexpected lookup"))
    launcher.open_browser(URL)
    assert calls == [URL]


@pytest.mark.parametrize("available", [False, True])
def test_macos_failure_preserves_manual_url(monkeypatch, capsys, available):
    monkeypatch.setattr(launcher, "sys", SimpleNamespace(platform="darwin", stderr=sys.stderr))
    monkeypatch.setattr(launcher.shutil, "which", lambda name: "/usr/bin/open" if available and name == "open" else None)
    def fail(*args, **kwargs):
        raise OSError("fixture failed to start")
    monkeypatch.setattr(launcher.subprocess, "Popen", fail)
    launcher.open_browser(URL)
    output = capsys.readouterr().err
    assert f"Open {URL} manually." in output
    assert ("Could not start" if available else "No desktop browser launcher") in output


@pytest.mark.skipif(os.name == "nt", reason="POSIX executable fixture")
def test_macos_dispatch_starts_real_opener_process(monkeypatch, tmp_path):
    # Exercise process creation and argument delivery on the current host,
    # without claiming to have launched a real macOS browser.
    opener = tmp_path / "open"
    output = tmp_path / "received-url"
    opener.write_text('#!/bin/sh\nprintf "%s" "$1" > "$LINKSCRIBE_TEST_RECEIVED"\n', encoding="utf-8")
    opener.chmod(0o700)
    monkeypatch.setenv("PATH", str(tmp_path))
    monkeypatch.setenv("LINKSCRIBE_TEST_RECEIVED", str(output))
    monkeypatch.setattr(launcher, "sys", SimpleNamespace(platform="darwin", stderr=sys.stderr))
    original = subprocess.Popen
    children = []
    def spawn(*args, **kwargs):
        child = original(*args, **kwargs)
        children.append(child)
        return child
    monkeypatch.setattr(launcher.subprocess, "Popen", spawn)
    launcher.open_browser(URL)
    assert len(children) == 1
    assert children[0].wait(timeout=5) == 0
    assert output.read_text(encoding="utf-8") == URL
