"""Optional translation cache diagnostics must not hang or follow manifest links."""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
import marian_translation as mt


@pytest.fixture
def cache(tmp_path, monkeypatch):
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_CACHE', str(tmp_path))
    for pair in mt.MODEL_SPECS:
        directory = tmp_path / pair
        directory.mkdir()
        files = {}
        for name in mt.RUNTIME_FILES:
            (directory / name).write_bytes(b'x')
            files[name] = {'bytes': 1, 'sha256': hashlib.sha256(b'x').hexdigest()}
        (directory / 'manifest.json').write_text(json.dumps({
            'format': 'linkscribe-marian-v1', 'pair': pair, 'source': mt.MODEL_SPECS[pair],
            'quantization': 'int8', 'files': files,
        }), encoding='utf-8')
    return tmp_path


def test_regular_manifest(cache):
    assert mt.cache_status()['pairs_cached'] == {'en-el': True, 'el-en': True}
    assert mt._read_manifest(cache / 'en-el', 'en-el', verify_files=True)['pair'] == 'en-el'


@pytest.mark.skipif(not hasattr(os, 'mkfifo'), reason='POSIX named pipe')
def test_fifo_does_not_block_status(cache):
    path = cache / 'en-el' / 'manifest.json'
    path.unlink()
    os.mkfifo(path)
    code = 'import json, marian_translation as mt; print(json.dumps(mt.cache_status()["pairs_cached"]))'
    result = subprocess.run([sys.executable, '-c', code], cwd=Path(mt.__file__).parent,
                            capture_output=True, text=True, check=True, timeout=2)
    assert json.loads(result.stdout) == {'en-el': False, 'el-en': True}
    assert path.is_fifo()


def test_linked_manifest_is_not_admitted(cache):
    path = cache / 'en-el' / 'manifest.json'
    other = cache / 'manifest-copy.json'
    path.rename(other)
    try:
        path.symlink_to(other)
    except OSError:
        pytest.skip('symlink creation unavailable')
    assert mt.cache_status()['pairs_cached'] == {'en-el': False, 'el-en': True}
    with pytest.raises(mt.TranslationError, match='damaged'):
        mt._read_manifest(cache / 'en-el', 'en-el', verify_files=True)
    assert path.is_symlink() and other.is_file()


def test_directory_manifest_is_not_admitted(cache):
    path = cache / 'en-el' / 'manifest.json'
    path.unlink()
    path.mkdir()
    assert mt.cache_status()['pairs_cached'] == {'en-el': False, 'el-en': True}
    assert path.is_dir()


def test_growth_after_size_check_is_rejected(cache, monkeypatch):
    path = cache / 'en-el' / 'manifest.json'
    # Valid JSON plus trailing whitespace would otherwise be admitted even
    # after growth beyond the advertised size limit between stat and read.
    original_stat = Path.stat
    def grow(self, *args, **kwargs):
        info = original_stat(self, *args, **kwargs)
        if self == path and info.st_size < 65536:
            with self.open('ab') as stream:
                stream.write(b' ' * 65536)
        return info
    monkeypatch.setattr(Path, 'stat', grow)
    assert mt.cache_status()['pairs_cached'] == {'en-el': False, 'el-en': True}


def test_growth_after_opened_size_check_is_rejected(cache, monkeypatch):
    path = cache / 'en-el' / 'manifest.json'
    identity = path.stat()
    original_fstat = os.fstat
    def grow(fd):
        info = original_fstat(fd)
        if (info.st_dev, info.st_ino) == (identity.st_dev, identity.st_ino) and info.st_size < 65536:
            with path.open('ab') as stream:
                stream.write(b' ' * 65536)
        return info
    monkeypatch.setattr(os, 'fstat', grow)
    assert mt.cache_status()['pairs_cached'] == {'en-el': False, 'el-en': True}
