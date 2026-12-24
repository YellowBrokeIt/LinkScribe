"""Prevent a repair from replacing cache files during native model initialization."""
import subprocess
import sys
from pathlib import Path

import marian_translation as mt


REPO_ROOT = Path(mt.__file__).resolve().parent
LOAD_CHILD = """
from pathlib import Path
import sys
import types
import marian_translation as mt
root = Path(sys.argv[1])
lock = mt._cache_setup_lock
mt._cache_setup_lock = lambda path: lock(path, timeout=0.25)
def validate(directory, pair, *, verify_files):
    assert directory == root / 'en-el' and pair == 'en-el' and verify_files
    (root / 'validated').touch()
mt._read_manifest = validate
def engine(*args, **kwargs):
    (root / 'engine').touch()
    return object()
def tokenizer(*, model_file):
    (root / Path(model_file).name).touch()
    return object()
sys.modules['ctranslate2'] = types.SimpleNamespace(Translator=engine)
sys.modules['sentencepiece'] = types.SimpleNamespace(SentencePieceProcessor=tokenizer)
try:
    assert len(mt._load_model('en-el', str(root), 1)) == 3
except mt.TranslationError as exc:
    if 'Another process is preparing' not in str(exc):
        raise
    print('contended', flush=True)
else:
    print('loaded', flush=True)
"""


def test_model_load_waits_for_other_process_repair(tmp_path):
    (tmp_path / 'en-el').mkdir()
    markers = ('validated', 'engine', 'source.spm', 'target.spm')

    def load():
        return subprocess.run(
            [sys.executable, '-c', LOAD_CHILD, str(tmp_path)],
            cwd=REPO_ROOT, capture_output=True, text=True, timeout=15,
        )

    with mt._cache_setup_lock(tmp_path):
        result = load()
        assert result.returncode == 0, result.stderr
        assert result.stdout.strip() == 'contended'
        assert not any((tmp_path / name).exists() for name in markers)
    result = load()
    assert result.returncode == 0, result.stderr
    assert result.stdout.strip() == 'loaded'
    assert all((tmp_path / name).is_file() for name in markers)
