"""An incomplete model transfer must not reach conversion or replace a cache."""
import hashlib
import io
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import zipfile

import pytest
import marian_translation as mt


def short_writer(monkeypatch, name):
    original_open = Path.open

    class ShortWriter:
        def __init__(self, handle):
            self.handle = handle

        def __enter__(self):
            return self

        def __exit__(self, *args):
            self.handle.close()

        def write(self, data):
            return self.handle.write(data[:-1])

    def opening(path, mode='r', *args, **kwargs):
        handle = original_open(path, mode, *args, **kwargs)
        return ShortWriter(handle) if mode == 'wb' and path.name == name else handle

    monkeypatch.setattr(Path, 'open', opening)


def make_archive(path):
    with zipfile.ZipFile(path, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name in sorted(mt.EXTRACT_FILES):
            archive.writestr(name, name.encode())


def test_download_rejects_short_disk_write(tmp_path, monkeypatch):
    body = b'owned model archive bytes'
    monkeypatch.setattr(mt.urllib.request, 'urlopen', lambda *a, **k: io.BytesIO(body))
    short_writer(monkeypatch, 'download.zip')
    spec = {'url': 'https://example.invalid/model', 'archive_bytes': len(body),
            'archive_sha256': hashlib.sha256(body).hexdigest()}
    with pytest.raises(mt.TranslationError, match='write'):
        mt._download_archive(spec, tmp_path / 'download.zip')


def test_extraction_rejects_short_disk_write(tmp_path, monkeypatch):
    archive = tmp_path / 'owned.zip'
    make_archive(archive)
    output = tmp_path / 'extracted'
    output.mkdir()
    short_writer(monkeypatch, 'source.spm')
    with pytest.raises(mt.TranslationError, match='write'):
        mt._extract_model(archive, output)


@pytest.mark.parametrize('damage', [None, 'source.spm', 'target.spm', 'LICENSE', 'README.md'])
def test_repair_checks_copied_source_files_before_install(tmp_path, monkeypatch, damage):
    root = tmp_path / 'cache'
    for pair in mt.MODEL_SPECS:
        directory = root / pair
        directory.mkdir(parents=True)
        (directory / 'model.bin').write_bytes(pair.encode())
    archive = tmp_path / 'owned.zip'
    make_archive(archive)
    body = archive.read_bytes()
    pair = 'en-el'
    spec = {**mt.MODEL_SPECS[pair], 'archive_bytes': len(body),
            'archive_sha256': hashlib.sha256(body).hexdigest()}
    monkeypatch.setitem(mt.MODEL_SPECS, pair, spec)
    monkeypatch.setattr(mt, 'cache_root', lambda: root)
    monkeypatch.setattr(mt.urllib.request, 'urlopen', lambda *a, **k: io.BytesIO(body))
    monkeypatch.setattr(mt.shutil, 'disk_usage', lambda _: SimpleNamespace(free=3_000_000_000))

    class Converter:
        def __init__(self, *_):
            pass

        def convert(self, directory, **_):
            path = Path(directory)
            path.mkdir()
            for name in ('model.bin', 'config.json', 'shared_vocabulary.json'):
                (path / name).write_bytes(b'converted fixture')

    converters = ModuleType('ctranslate2.converters')
    converters.MarianConverter = Converter
    package = ModuleType('ctranslate2')
    package.converters = converters
    monkeypatch.setitem(sys.modules, 'ctranslate2', package)
    monkeypatch.setitem(sys.modules, 'ctranslate2.converters', converters)
    monkeypatch.setitem(sys.modules, 'sentencepiece', ModuleType('sentencepiece'))
    monkeypatch.setattr(mt.importlib.metadata, 'version', lambda _: 'fixture')
    original_copy = mt.shutil.copyfile

    def copy(source, destination, *args, **kwargs):
        result = original_copy(source, destination, *args, **kwargs)
        if source.name == damage:
            data = destination.read_bytes()
            destination.write_bytes(bytes([data[0] ^ 1]) + data[1:])
        return result

    monkeypatch.setattr(mt.shutil, 'copyfile', copy)
    if damage:
        with pytest.raises(mt.TranslationError, match='copy'):
            mt.prepare_model(pair, repair=True)
        assert (root / pair / 'model.bin').read_bytes() == pair.encode()
    else:
        assert mt.prepare_model(pair, repair=True) == root / pair
        assert (root / pair / 'model.bin').read_bytes() == b'converted fixture'
        assert mt._read_manifest(root / pair, pair, verify_files=True)['pair'] == pair
        for name in ('source.spm', 'target.spm', 'LICENSE', 'README.md'):
            assert (root / pair / name).read_bytes() == name.encode()
    assert (root / 'el-en' / 'model.bin').read_bytes() == b'el-en'
    assert sorted(p.name for p in root.iterdir()) == ['.setup.lock', 'el-en', 'en-el']
