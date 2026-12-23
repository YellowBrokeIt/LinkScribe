"""Exercise the setup lock with real independent processes, without ML downloads."""
import subprocess
import sys
import time
from pathlib import Path

import pytest

import marian_translation as mt


REPO_ROOT = Path(mt.__file__).resolve().parent
CHILD = """
from pathlib import Path
import sys
import time
import marian_translation as mt
root = Path(sys.argv[1])
mode = sys.argv[2]
try:
    with mt._cache_setup_lock(root, timeout=0.25 if mode == 'probe' else 5):
        (root / 'acquired').touch()
        if mode == 'hold':
            time.sleep(60)
except mt.TranslationError as exc:
    if mode != 'probe' or 'Another process is preparing' not in str(exc):
        raise
    print('contended', flush=True)
else:
    print('acquired', flush=True)
"""


def start_child(root, mode):
    return subprocess.Popen(
        [sys.executable, '-c', CHILD, str(root), mode],
        cwd=REPO_ROOT, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )


def stop_child(child):
    if child.poll() is None:
        child.kill()
    child.communicate(timeout=10)


def test_other_process_times_out_without_entering_locked_cache(tmp_path):
    with mt._cache_setup_lock(tmp_path):
        child = start_child(tmp_path, 'probe')
        try:
            out, err = child.communicate(timeout=15)
            assert child.returncode == 0, err
            assert out.strip() == 'contended'
            assert not (tmp_path / 'acquired').exists()
        finally:
            stop_child(child)
    child = start_child(tmp_path, 'probe')
    try:
        out, err = child.communicate(timeout=15)
        assert child.returncode == 0, err
        assert out.strip() == 'acquired'
        assert (tmp_path / 'acquired').exists()
    finally:
        stop_child(child)
    assert (tmp_path / '.setup.lock').is_file()


def test_forced_process_exit_releases_lock(tmp_path):
    child = start_child(tmp_path, 'hold')
    try:
        deadline = time.monotonic() + 15
        while not (tmp_path / 'acquired').exists():
            if child.poll() is not None or time.monotonic() >= deadline:
                pytest.fail('child failed to acquire setup lock')
            time.sleep(0.02)
        with pytest.raises(mt.TranslationError, match='Another process is preparing'):
            with mt._cache_setup_lock(tmp_path, timeout=0.15):
                pytest.fail('entered another process\'s locked cache')
    finally:
        stop_child(child)
    with mt._cache_setup_lock(tmp_path, timeout=2):
        assert (tmp_path / '.setup.lock').is_file()


def test_body_exception_releases_lock(tmp_path):
    with pytest.raises(RuntimeError, match='setup failure'):
        with mt._cache_setup_lock(tmp_path):
            raise RuntimeError('setup failure')
    with mt._cache_setup_lock(tmp_path, timeout=0.15):
        assert (tmp_path / '.setup.lock').is_file()


PREPARE_CHILD = """
from pathlib import Path
import sys
import marian_translation as mt
root = Path(sys.argv[1])
mt.cache_root = lambda: root
lock = mt._cache_setup_lock
mt._cache_setup_lock = lambda path: lock(path, timeout=0.25)
def validate(directory, pair, *, verify_files):
    assert directory == root / 'en-el' and pair == 'en-el' and verify_files
    (root / 'validated').touch()
mt._read_manifest = validate
try:
    assert mt.prepare_model('en-el') == root / 'en-el'
except mt.TranslationError as exc:
    if 'Another process is preparing' not in str(exc):
        raise
    print('contended', flush=True)
else:
    print('prepared', flush=True)
"""


def test_prepare_model_does_not_validate_cache_during_other_process_setup(tmp_path):
    (tmp_path / 'en-el').mkdir()

    def prepare():
        return subprocess.run(
            [sys.executable, '-c', PREPARE_CHILD, str(tmp_path)],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=15,
        )

    with mt._cache_setup_lock(tmp_path):
        result = prepare()
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == 'contended'
        assert not (tmp_path / 'validated').exists()
    result = prepare()
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'prepared'
    assert (tmp_path / 'validated').exists()
