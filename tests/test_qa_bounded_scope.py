from pathlib import Path
import sys
import json
import pytest

sys.path.insert(0, str(Path(__file__).parent))
import qa_bounded_scope as qa


def fixture(tmp_path):
    proc = tmp_path / 'proc'
    directory = proc / 'root/sys/fs/cgroup/qa.scope'
    directory.mkdir(parents=True)
    (proc / 'cgroup').write_text('0::/qa.scope\n')
    (proc / 'mountinfo').write_text('1 2 0:1 / /sys/fs/cgroup rw - cgroup2 cgroup rw\n')
    for name, value in {'memory.max': qa.CAP, 'memory.swap.max': 0, 'memory.swap.current': 0,
                        'cpu.max': '400000 100000', 'memory.current': 100,
                        'memory.peak': 200, 'memory.events': 'max 0\noom 0\noom_kill 0\n'}.items():
        (directory / name).write_text(str(value))
    return proc, directory


def test_scope_and_pressure(tmp_path):
    proc, directory = fixture(tmp_path)
    before = qa.snapshot(proc)
    (directory / 'memory.peak').write_text('500')
    (directory / 'memory.events').write_text('max 3\noom 0\noom_kill 0\n')
    assert qa.compare(before, qa.snapshot(proc)) == {'max': 3, 'oom': 0, 'oom_kill': 0}


@pytest.mark.parametrize('name,value', [('memory.max', 'max'), ('memory.max', '1'),
    ('memory.swap.max', 'max'), ('memory.swap.max', '1'), ('memory.swap.current', '1'), ('cpu.max', '500000 100000'),
    ('cpu.max', '400000 0'), ('memory.peak', str(qa.CAP + 1)), ('memory.current', '201')])
def test_reject_wrong_limit(tmp_path, name, value):
    proc, directory = fixture(tmp_path)
    (directory / name).write_text(value)
    with pytest.raises(ValueError):
        qa.validate(qa.snapshot(proc))


@pytest.mark.parametrize('value', ['max 0\noom 1\noom_kill 0', 'max 0\noom 0\noom_kill 1',
    'max 0\noom 0\noom_kill 0\noom_group_kill 0', 'max 0\noom -1\noom_kill 0',
    'max 0\noom 0\noom 0\noom_kill 0', 'max 0\noom 0'])
def test_reject_bad_event_evidence(tmp_path, value):
    proc, directory = fixture(tmp_path)
    before = qa.snapshot(proc)
    (directory / 'memory.events').write_text(value)
    with pytest.raises(ValueError):
        qa.compare(before, qa.snapshot(proc))


def test_command_not_started_on_wrong_scope(tmp_path, monkeypatch):
    proc, directory = fixture(tmp_path)
    (directory / 'memory.swap.max').write_text('1')
    monkeypatch.setattr(qa, 'snapshot', lambda: qa_snapshot(proc))
    output = tmp_path / 'report.json'
    marker = tmp_path / 'marker'
    command = [sys.executable, '-c', f'open({str(marker)!r}, "w").close()']
    assert qa.main(['--output', str(output), '--', *command]) == 1
    assert not marker.exists() and not json.loads(output.read_text())['bounded_scope_passed']
    with pytest.raises(FileExistsError):
        qa.main(['--output', str(output), '--', *command])


qa_snapshot = qa.snapshot


def test_real_child_exit_is_preserved(tmp_path, monkeypatch):
    proc, _ = fixture(tmp_path)
    monkeypatch.setattr(qa, 'snapshot', lambda: qa_snapshot(proc))
    for code in (0, 7):
        output = tmp_path / f'{code}.json'
        assert qa.main(['--output', str(output), '--', sys.executable, '-c', f'exit({code})']) == bool(code)
        report = json.loads(output.read_text())
        assert report['exit_code'] == code and report['whole_machine_fit_approved'] is False
