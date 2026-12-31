"""Do not erase or complete a replaced environment after a subprocess returns."""
import subprocess

import pytest
from test_linux_bundle import bundle, candidate, _change_inventory, pytestmark


@pytest.mark.parametrize('replacement', ['directory', 'symlink'])
def test_failed_real_pip_preserves_replacement(candidate, monkeypatch, replacement):
    _change_inventory(candidate, 'missing-linkscribe-fixture==1.0\n', {'bundle-probe': ''})
    venv = candidate / '.venv'
    moved = candidate / 'interrupted-original'
    foreign = candidate / 'foreign'
    foreign.mkdir()
    (foreign / 'keep.txt').write_text('existing environment')
    run = subprocess.run

    def replace_after_failed_pip(args, **kwargs):
        try:
            return run(args, **kwargs)
        except subprocess.CalledProcessError:
            raise
        finally:
            if '--dry-run' in args:
                venv.rename(moved)
                if replacement == 'symlink':
                    venv.symlink_to(foreign, target_is_directory=True)
                else:
                    foreign.rename(venv)

    monkeypatch.setattr(bundle.subprocess, 'run', replace_after_failed_pip)
    with pytest.raises(subprocess.CalledProcessError):
        bundle.install(candidate)
    assert (venv / 'keep.txt').read_text() == 'existing environment'
    assert (moved / bundle._INSTALL_MARKER).is_file()
    assert (moved / 'bin/python').is_file()


def test_replacement_after_successful_venv_stops_before_pip(candidate, monkeypatch):
    venv = candidate / '.venv'
    moved = candidate / 'interrupted-original'
    calls = []
    run = subprocess.run

    def replace_after_venv(args, **kwargs):
        calls.append(args)
        if args[1:3] == ['-m', 'venv']:
            result = run(args, **kwargs)
            venv.rename(moved)
            venv.mkdir()
            (venv / 'keep.txt').write_text('existing environment')
            return result
        pytest.fail('installer attempted another command in the replacement environment')

    monkeypatch.setattr(bundle.subprocess, 'run', replace_after_venv)
    with pytest.raises(ValueError, match='environment changed'):
        bundle.install(candidate)
    assert len(calls) == 1
    assert (venv / 'keep.txt').read_text() == 'existing environment'
    assert (moved / bundle._INSTALL_MARKER).is_file()


def test_replacement_after_successful_pip_check_cannot_report_success(candidate, monkeypatch):
    venv = candidate / '.venv'
    moved = candidate / 'interrupted-original'
    run = subprocess.run

    def replace_after_check(args, **kwargs):
        result = run(args, **kwargs)
        if args[-1] == 'check':
            venv.rename(moved)
            venv.mkdir()
            # Even a valid marker from another interrupted installation is not ours.
            (venv / bundle._INSTALL_MARKER).write_bytes(bundle._marker_contents(venv.lstat()))
            (venv / 'keep.txt').write_text('existing environment')
        return result

    monkeypatch.setattr(bundle.subprocess, 'run', replace_after_check)
    with pytest.raises(ValueError, match='environment changed'):
        bundle.install(candidate)
    assert (venv / 'keep.txt').read_text() == 'existing environment'
    assert (venv / bundle._INSTALL_MARKER).is_file()
    assert (moved / bundle._INSTALL_MARKER).is_file()
