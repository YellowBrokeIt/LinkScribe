"""Desktop startup cancellation and post-spawn deadline regression controls."""
import subprocess
import sys

import pytest
import desktop_launcher as launcher


@pytest.mark.parametrize('foreground', [False, True])
def test_cancel_before_startup_returns_normal_interrupt(monkeypatch, capsys, foreground):
    def interrupted(_):
        raise KeyboardInterrupt
    monkeypatch.setattr(launcher, 'ensure_server', interrupted)
    monkeypatch.setattr(launcher, 'open_browser', lambda _: pytest.fail('browser opened'))
    try:
        result = launcher.main(foreground=foreground)
    except KeyboardInterrupt:
        pytest.fail("startup interrupt escaped the desktop entry point")
    assert result == 130
    assert 'ready' not in capsys.readouterr().out


def test_cancel_after_spawn_reaps_real_child_and_releases_lock(monkeypatch, tmp_path):
    children = []
    original_popen = subprocess.Popen
    def spawn(*args, **kwargs):
        child = original_popen(*args, **kwargs)
        children.append(child)
        return child
    def probe(*args, **kwargs):
        if children:
            raise KeyboardInterrupt
        return False
    original_ensure = launcher.ensure_server
    monkeypatch.setattr(launcher, 'ensure_server', lambda _: original_ensure(tmp_path))
    monkeypatch.setattr(launcher, 'probe', probe)
    monkeypatch.setattr(launcher, '_server_command', lambda *a, **k: [sys.executable, '-c', 'import time; time.sleep(60)'])
    monkeypatch.setattr(launcher.subprocess, 'Popen', spawn)
    monkeypatch.setattr(launcher, 'open_browser', lambda _: pytest.fail('browser opened'))
    try:
        try:
            result = launcher.main(foreground=True)
        except KeyboardInterrupt:
            pytest.fail("startup interrupt escaped after child spawn")
        assert result == 130
        assert len(children) == 1 and children[0].poll() is not None
        with launcher._startup_lock(tmp_path, timeout=0.1):
            pass
    finally:
        for child in children:
            launcher._stop_owned_child(child)


@pytest.mark.parametrize('late_health', [False, True])
def test_post_spawn_deadline_never_oversleeps_or_accepts_late_health(monkeypatch, tmp_path, late_health):
    # Simulate scheduler time without using wall-clock timing as an assertion.
    clock = [10.0]
    seen_timeouts = []
    sleeps = []
    class Child:
        stopped = False
        def poll(self):
            return 0 if self.stopped else None
        def terminate(self):
            self.stopped = True
        def wait(self, timeout):
            return 0
    child = Child()
    def probe(*args, **kwargs):
        if 'timeout' not in kwargs:
            return False
        seen_timeouts.append(kwargs['timeout'])
        if late_health:
            clock[0] += 0.06
        return late_health
    def sleep(seconds):
        sleeps.append(seconds)
        clock[0] += seconds
    monkeypatch.setattr(launcher.time, 'monotonic', lambda: clock[0])
    monkeypatch.setattr(launcher.time, 'sleep', sleep)
    monkeypatch.setattr(launcher, 'probe', probe)
    monkeypatch.setattr(launcher.subprocess, 'Popen', lambda *a, **k: child)
    with pytest.raises(launcher.LauncherError, match='did not become healthy'):
        launcher._ensure_server_locked(tmp_path, port=8765, startup_timeout=0.05)
    assert child.stopped
    assert len(seen_timeouts) == 1 and 0 < seen_timeouts[0] <= 0.050001
    assert all(0 < seconds <= 0.050001 for seconds in sleeps)
    assert clock[0] <= (10.060001 if late_health else 10.050001)


def test_ready_within_deadline_is_not_stopped(monkeypatch, tmp_path):
    class Child:
        def poll(self):
            return None
    child = Child()
    monkeypatch.setattr(launcher, 'probe', lambda *a, **k: 'timeout' in k)
    monkeypatch.setattr(launcher.subprocess, 'Popen', lambda *a, **k: child)
    monkeypatch.setattr(launcher, '_stop_owned_child', lambda _: pytest.fail('stopped healthy child'))
    assert launcher._ensure_server_locked(tmp_path, port=8765, startup_timeout=1) is child
