import sys,types
import pytest
import importlib.util
from pathlib import Path

SPEC = importlib.util.spec_from_file_location('prepare_speech_completeness', Path(__file__).resolve().parents[1] / 'distribution/prepare_speech.py')
prepare_speech = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(prepare_speech)
prepare, REQUIRED = prepare_speech.prepare, prepare_speech.REQUIRED

@pytest.mark.parametrize('defect', ['empty_optional','directory_optional','broken_optional','empty_extra_vocab','invalid_vocab_name','too_many_vocab'])
def test_prepare_rejects_incomplete_snapshot(tmp_path, monkeypatch, defect):
    for name in (*REQUIRED, 'vocabulary.json'):
        (tmp_path / name).write_bytes(b'fixture')
    optional = tmp_path / 'preprocessor_config.json'
    if defect == 'empty_optional':
        optional.touch()
    elif defect == 'directory_optional':
        optional.mkdir()
    elif defect == 'broken_optional':
        try:
            optional.symlink_to(tmp_path / 'missing-blob')
        except OSError:
            pytest.skip('Symlink creation unavailable')
    elif defect == 'empty_extra_vocab':
        (tmp_path / 'vocabulary.txt').touch()
    elif defect == 'invalid_vocab_name':
        (tmp_path / 'vocabulary.json').rename(tmp_path / 'vocabulary.json.incomplete')
    elif defect == 'too_many_vocab':
        for i in range(16):
            (tmp_path / f'vocabulary.{i}').write_bytes(b'fixture')
    package = types.ModuleType('faster_whisper')
    utils = types.ModuleType('faster_whisper.utils')
    utils.download_model = lambda size, *, local_files_only: str(tmp_path)
    monkeypatch.setitem(sys.modules, 'faster_whisper', package)
    monkeypatch.setitem(sys.modules, 'faster_whisper.utils', utils)
    monkeypatch.setenv('HF_HUB_OFFLINE', '0')
    with pytest.raises(ValueError, match='Incomplete speech model'):
        prepare('tiny', check_only=True)
