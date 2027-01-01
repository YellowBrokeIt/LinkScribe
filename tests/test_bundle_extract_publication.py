"""Exercise offline extraction publication with real ZIPs and directory changes."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

import pytest
from distribution import linux_bundle as bundle

pytestmark = pytest.mark.skipif(sys.platform != 'linux', reason='Linux offline bundle')


@pytest.fixture(params=[zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
def archive(tmp_path, request):
    path = tmp_path / 'fixture.zip'
    payload = {name: (name + '\n').encode() for name in bundle.RUNTIME}
    payload['wheels/demo-1.0-py3-none-any.whl'] = b'wheel fixture'
    manifest = {'format': 1, 'commit': '1' * 40, 'target': bundle.target(),
                'files': {name: hashlib.sha256(data).hexdigest() for name, data in payload.items()}}
    with zipfile.ZipFile(path, 'w', compression=request.param) as z:
        for name, data in payload.items():
            z.writestr('LinkScribe/' + name, data)
        z.writestr('LinkScribe/' + bundle.MANIFEST, json.dumps(manifest).encode())
    return path, payload


def test_destination_only_published_after_verification(tmp_path, archive, monkeypatch):
    source, payload = archive
    destination = tmp_path / 'output'
    original = bundle.verify
    observed = []

    def verify(path):
        observed.append(path)
        assert not destination.exists()
        return original(path)

    monkeypatch.setattr(bundle, 'verify', verify)
    assert bundle.extract(source, destination) == destination
    assert len(observed) == 1 and observed[0] != destination
    assert not observed[0].exists()
    for name, data in payload.items():
        assert (destination / name).read_bytes() == data
    assert original(destination)
    assert destination.stat().st_mode & 0o777 == 0o700
    assert not list(tmp_path.glob('.linkscribe-extract-*'))


def _replace_destination(destination):
    if destination.exists():
        destination.rename(destination.with_name('moved-original'))
    destination.mkdir()
    (destination / 'keep.txt').write_text('unrelated data', encoding='utf-8')


@pytest.mark.parametrize('fail_copy', [True, False])
def test_concurrent_destination_is_preserved(tmp_path, archive, monkeypatch, fail_copy):
    source, _ = archive
    destination = tmp_path / 'output'
    original = bundle._copy_member
    changed = False

    def copy(*args):
        nonlocal changed
        original(*args)
        if not changed and args[2].filename != 'LinkScribe/' + bundle.MANIFEST:
            changed = True
            _replace_destination(destination)
            if fail_copy:
                raise OSError('injected write failure')

    monkeypatch.setattr(bundle, '_copy_member', copy)
    with pytest.raises((OSError, ValueError)):
        bundle.extract(source, destination)
    assert changed
    assert (destination / 'keep.txt').read_text(encoding='utf-8') == 'unrelated data'
    assert [p.name for p in destination.iterdir()] == ['keep.txt']
    assert not list(tmp_path.glob('.linkscribe-extract-*'))


def test_replaced_staging_directory_is_not_deleted_or_used(tmp_path, archive, monkeypatch):
    source, _ = archive
    destination = tmp_path / 'output'
    original = bundle._copy_member
    changed = []

    def copy(*args):
        original(*args)
        if not changed and args[2].filename == 'LinkScribe/' + bundle.RUNTIME[0]:
            path = Path(args[3].name).parent
            path.rename(tmp_path / 'moved-stage')
            path.mkdir()
            (path / 'keep.txt').write_text('unrelated data', encoding='utf-8')
            changed.append(path)

    monkeypatch.setattr(bundle, '_copy_member', copy)
    with pytest.raises((ValueError, OSError)):
        bundle.extract(source, destination)
    assert changed
    assert (changed[0] / 'keep.txt').read_text(encoding='utf-8') == 'unrelated data'
    assert [p.name for p in changed[0].iterdir()] == ['keep.txt']
    assert (tmp_path / 'moved-stage' / bundle.RUNTIME[0]).exists()


def test_verification_failure_leaves_no_partial_bundle(tmp_path, archive, monkeypatch):
    source, _ = archive
    destination = tmp_path / 'output'

    def reject(path):
        raise ValueError('injected verification failure')

    monkeypatch.setattr(bundle, 'verify', reject)
    with pytest.raises(ValueError, match='injected verification failure'):
        bundle.extract(source, destination)
    assert not destination.exists()
    assert not list(tmp_path.glob('.linkscribe-extract-*'))


@pytest.mark.parametrize('symlink', [False, True])
def test_existing_destination_is_unchanged(tmp_path, archive, symlink):
    source, _ = archive
    destination = tmp_path / 'output'
    if symlink:
        destination.symlink_to(tmp_path / 'absent')
    else:
        destination.mkdir()
        (destination / 'keep.txt').write_text('keep', encoding='utf-8')
    with pytest.raises(FileExistsError):
        bundle.extract(source, destination)
    if symlink:
        assert destination.is_symlink() and not destination.exists()
    else:
        assert (destination / 'keep.txt').read_text(encoding='utf-8') == 'keep'
    assert not list(tmp_path.glob('.linkscribe-extract-*'))
