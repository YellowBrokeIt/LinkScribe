"""Chromium and Firefox-only desktop installs must open the local app."""
import os
import subprocess
import sys
from types import SimpleNamespace

import pytest

import desktop_launcher as launcher

URL = 'http://127.0.0.1:8765'


@pytest.mark.skipif(os.name == 'nt', reason='POSIX executable fixtures')
@pytest.mark.parametrize('name', ['chromium', 'chromium-browser', 'firefox'])
@pytest.mark.parametrize('xdg_fails', [False, True])
def test_linux_alternative_opener(tmp_path, monkeypatch, capsys, name, xdg_fails):
    received = tmp_path / 'received'
    monkeypatch.setenv('PATH', str(tmp_path))
    monkeypatch.setenv('LINKSCRIBE_TEST_RECEIVED', str(received))
    monkeypatch.setattr(launcher, 'sys', SimpleNamespace(platform='linux', stderr=sys.stderr))
    browser = tmp_path / name
    browser.write_text('#!/bin/sh\nprintf "%s" "$1" > "$LINKSCRIBE_TEST_RECEIVED"\n', encoding='utf-8')
    browser.chmod(0o700)
    if xdg_fails:
        xdg = tmp_path / 'xdg-open'
        xdg.write_text('#!/bin/sh\nexit 1\n', encoding='utf-8')
        xdg.chmod(0o700)
    launcher.open_browser(URL)
    assert received.read_text(encoding='utf-8') == URL
    assert not capsys.readouterr().err


def test_default_opener_prevents_alternate_browser_launch(monkeypatch):
    monkeypatch.setattr(launcher, 'sys', SimpleNamespace(platform='linux', stderr=sys.stderr))
    monkeypatch.setattr(launcher.shutil, 'which', lambda name: '/fake/' + name if name != 'google-chrome' else None)
    calls = []
    def spawn(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(wait=lambda timeout: 0)
    monkeypatch.setattr(launcher.subprocess, 'Popen', spawn)
    launcher.open_browser(URL)
    assert calls == [['/fake/xdg-open', URL]]
