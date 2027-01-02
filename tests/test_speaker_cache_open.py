"""Exercise real POSIX cache replacement between inventory and file open."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys

import pytest

import diarization as speaker


@pytest.mark.skipif(not hasattr(os, 'mkfifo') or not hasattr(os, 'O_NONBLOCK'),
                    reason='POSIX FIFO behavior')
@pytest.mark.parametrize('linked', [False, True])
def test_fifo_replacement_rejected_without_hanging(tmp_path, linked):
    # Use a subprocess so the pre-fix blocking open cannot hang pytest.
    source = '''
import os, sys
from pathlib import Path
import diarization as speaker
root = Path(sys.argv[1])
entry = root / 'model.ckpt'
target = root / 'payload.bin' if sys.argv[2] == 'True' else entry
target.write_bytes(b'valid model')
if target != entry:
    entry.symlink_to(target)
original = speaker._model_inventory

def swap(path):
    inventory = original(path)
    target.unlink()
    os.mkfifo(target)
    return inventory

speaker._model_inventory = swap
try:
    speaker._model_fingerprints(root)
except speaker.DiarizationError:
    print('rejected', flush=True)
else:
    raise AssertionError('replacement must not be accepted')
'''
    result = subprocess.run([sys.executable, '-c', source, str(tmp_path), str(linked)],
                            cwd=Path(speaker.__file__).parent, capture_output=True,
                            text=True, timeout=2, check=True)
    assert result.stdout.strip() == 'rejected'


def test_regular_and_linked_cache_bytes_unchanged(tmp_path):
    model = tmp_path / 'model.ckpt'
    model.write_bytes(b'model data' * 200000)
    expected = hashlib.sha256(model.read_bytes()).hexdigest()
    assert speaker._model_fingerprints(tmp_path) == {model.name: expected}
    target = tmp_path / 'alias.yaml'
    try:
        target.symlink_to(model)
    except (OSError, NotImplementedError):
        pytest.skip('symlink creation unavailable')
    assert speaker._model_fingerprints(tmp_path) == {model.name: expected, target.name: expected}
