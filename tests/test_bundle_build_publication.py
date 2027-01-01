"""Verify atomic offline archive publication with actual ZIP and Git fixtures."""
from pathlib import Path
import subprocess
import zipfile

import pytest

from test_linux_bundle import bundle, candidate, pytestmark


@pytest.mark.parametrize("fallback", [False, True])
def test_output_hidden_until_complete(candidate, tmp_path, monkeypatch, fallback):
    if fallback:
        monkeypatch.setattr(bundle, "_try_publish_noreplace", lambda *args: False)
    output = tmp_path / 'final.zip'
    original = zipfile.ZipFile.writestr
    observed = []

    def write(archive, *args, **kwargs):
        if archive.mode == 'w':
            observed.append(not output.exists())
        return original(archive, *args, **kwargs)

    monkeypatch.setattr(zipfile.ZipFile, 'writestr', write)
    manifest = bundle.build(tmp_path / 'checkout', tmp_path / 'wheelhouse', output)
    assert observed and all(observed)
    dest = tmp_path / 'verified'
    assert bundle.extract(output, dest) == dest
    assert bundle.verify(dest)
    assert manifest['files'] == {name: bundle.digest(dest / name) for name in manifest['files']}
    assert not list(tmp_path.glob('.linkscribe-build-*'))


@pytest.mark.parametrize("fallback", [False, True])
@pytest.mark.parametrize('fail_write', [True, False])
@pytest.mark.parametrize('kind', ['file', 'symlink'])
def test_competing_output_is_not_removed_or_overwritten(candidate, tmp_path, monkeypatch, fail_write, kind, fallback):
    if fallback:
        monkeypatch.setattr(bundle, "_try_publish_noreplace", lambda *args: False)
    output = tmp_path / 'final.zip'
    original = zipfile.ZipFile.writestr
    changed = False
    sentinel = tmp_path / 'untouched'
    sentinel.write_bytes(b'other data')

    def write(archive, *args, **kwargs):
        nonlocal changed
        result = original(archive, *args, **kwargs)
        if not changed and archive.mode == 'w':
            changed = True
            if output.exists():
                output.rename(tmp_path / 'moved-original.zip')
            if kind == 'symlink':
                output.symlink_to(sentinel)
            else:
                output.write_bytes(b'other data')
            if fail_write:
                raise OSError('injected write failure')
        return result

    monkeypatch.setattr(zipfile.ZipFile, 'writestr', write)
    with pytest.raises(OSError):
        bundle.build(tmp_path / 'checkout', tmp_path / 'wheelhouse', output)
    assert changed
    assert output.read_bytes() == b'other data'
    assert sentinel.read_bytes() == b'other data'
    assert output.is_symlink() == (kind == 'symlink')
    assert not list(tmp_path.glob('.linkscribe-build-*'))


def test_replaced_staged_archive_is_not_published_or_deleted(candidate, tmp_path, monkeypatch):
    output = tmp_path / 'final.zip'
    original = zipfile.ZipFile.writestr
    changed = []

    def write(archive, *args, **kwargs):
        result = original(archive, *args, **kwargs)
        if not changed and archive.mode == 'w':
            path = Path(archive.fp.name)
            path.rename(tmp_path / 'moved-archive.zip')
            path.write_bytes(b'other data')
            changed.append(path)
        return result

    monkeypatch.setattr(zipfile.ZipFile, 'writestr', write)
    with pytest.raises((OSError, ValueError)):
        bundle.build(tmp_path / 'checkout', tmp_path / 'wheelhouse', output)
    assert changed and changed[0] != output
    assert changed[0].read_bytes() == b'other data'
    assert not output.exists()


def test_failed_write_leaves_no_partial_archive(candidate, tmp_path, monkeypatch):
    output = tmp_path / 'final.zip'

    def reject(*args, **kwargs):
        raise OSError('injected write failure')

    monkeypatch.setattr(zipfile.ZipFile, 'writestr', reject)
    with pytest.raises(OSError, match='injected write failure'):
        bundle.build(tmp_path / 'checkout', tmp_path / 'wheelhouse', output)
    assert not output.exists()
    assert not list(tmp_path.glob('.linkscribe-build-*'))


def test_published_archive_runs_actual_offline_install(candidate, tmp_path):
    output = tmp_path / 'final.zip'
    bundle.build(tmp_path / 'checkout', tmp_path / 'wheelhouse', output)
    destination = tmp_path / 'installed'
    bundle.extract(output, destination)
    python = bundle.install(destination)
    assert subprocess.check_output([str(python), '-c', 'import bundle_probe; print(bundle_probe.VALUE)']).strip() == b'42'
    assert bundle.verify(destination)
    assert not list(tmp_path.glob('.linkscribe-build-*'))
