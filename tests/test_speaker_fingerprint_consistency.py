"""A cache digest must describe one stable set of bytes, not a moving file."""
import hashlib
from pathlib import Path

import pytest

import diarization as speaker


@pytest.mark.parametrize('change', ['replace', 'modify', 'truncate', 'append', 'remove', 'add', 'earlier_file'])
def test_cache_change_during_fingerprinting_is_rejected(monkeypatch, tmp_path, change):
    first = tmp_path / 'a.ckpt'
    second = tmp_path / 'b.yaml'
    first.write_bytes(b'a' * (2 * 1024 * 1024 + 19))
    second.write_bytes(b'config: original\n')
    original_open = Path.open
    original_model_open = speaker._open_model_file
    mutated = False
    observed = []

    class Reader:
        def __init__(self, source, path):
            self.source, self.path = source, path
        def __enter__(self):
            self.source.__enter__()
            return self
        def __exit__(self, *exc):
            return self.source.__exit__(*exc)
        def fileno(self):
            return self.source.fileno()
        def read(self, size):
            nonlocal mutated
            assert 0 < size <= 1024 * 1024
            result = self.source.read(size)
            observed.append(self.path.name)
            if not mutated and self.path == (second if change == 'earlier_file' else first):
                mutated = True
                if change == 'replace':
                    replacement = tmp_path / 'replacement.tmp'
                    replacement.write_bytes(b'new')
                    replacement.replace(first)
                elif change == 'modify':
                    with original_open(first, 'r+b') as out:
                        out.write(b'changed')
                elif change == 'truncate':
                    with original_open(first, 'r+b') as out:
                        out.truncate(10)
                elif change == 'append':
                    with original_open(first, 'ab') as out:
                        out.write(b'extra')
                elif change == 'remove':
                    second.unlink()
                elif change == 'add':
                    (tmp_path / 'c.ckpt').write_bytes(b'new model')
                else:
                    with original_open(first, 'ab') as out:
                        out.write(b'extra')
            return result

    def wrapped(path):
        source = original_model_open(path)
        if path in (first, second):
            return Reader(source, path)
        return source

    monkeypatch.setattr(speaker, '_open_model_file', wrapped)
    with pytest.raises(speaker.DiarizationError, match='cached speaker model files'):
        speaker._model_fingerprints(tmp_path)
    assert mutated and observed


def test_stable_cache_retains_exact_hashes_and_ignores_unrelated_files(tmp_path):
    payloads = {'a.ckpt': b'\x00' * (1024 * 1024 + 3), 'b.yaml': b'config: test\n', 'empty.ckpt': b''}
    for name, value in payloads.items():
        (tmp_path / name).write_bytes(value)
    (tmp_path / 'notes.txt').write_text('not a model', encoding='utf-8')
    (tmp_path / 'folder.ckpt').mkdir()
    expected = {name: hashlib.sha256(value).hexdigest() for name, value in payloads.items()}
    assert speaker._model_fingerprints(tmp_path) == expected
    assert speaker._model_fingerprints(tmp_path / 'nonexistent') == {}


def test_symlink_cache_file_still_hashes_resolved_bytes(tmp_path):
    target = tmp_path / 'payload.bin'
    target.write_bytes(b'linked model')
    try:
        (tmp_path / 'linked.ckpt').symlink_to(target)
    except (OSError, NotImplementedError):
        pytest.skip('symlink creation unavailable')
    assert speaker._model_fingerprints(tmp_path) == {'linked.ckpt': hashlib.sha256(b'linked model').hexdigest()}
