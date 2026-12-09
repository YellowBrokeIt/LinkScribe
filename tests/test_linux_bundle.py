"""Exercise a real offline pip installation with a tiny owned wheel fixture."""
import importlib.util
import json
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

import pytest

SPEC = importlib.util.spec_from_file_location('linux_bundle', Path(__file__).resolve().parents[1] / 'distribution/linux_bundle.py')
bundle = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bundle)
pytestmark = pytest.mark.skipif(sys.platform != 'linux' or not shutil.which('ffmpeg'), reason='Linux bundle with system ffmpeg')


def wheel(path):
    info = 'bundle_probe-1.0.dist-info/'
    with zipfile.ZipFile(path, 'w') as archive:
        archive.writestr('bundle_probe.py', 'VALUE = 42\n')
        archive.writestr(info + 'METADATA', 'Metadata-Version: 2.1\nName: bundle-probe\nVersion: 1.0\n')
        archive.writestr(info + 'WHEEL', 'Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
        archive.writestr(info + 'RECORD', '\n'.join(name + ',,' for name in archive.namelist()) + '\n' + info + 'RECORD,,\n')


@pytest.fixture
def candidate(tmp_path):
    root = tmp_path / 'checkout'
    root.mkdir()
    for name in bundle.RUNTIME:
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text('fixture\n')
    (root / 'requirements.txt').write_text('bundle-probe==1.0\n')
    for args in (['init', '-q'], ['add', '.'], ['-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid', 'commit', '-qm', 'fixture']):
        subprocess.run(['git', '-C', str(root), *args], check=True)
    (root / 'app.py').write_text('uncommitted change\n')
    (root / 'data').mkdir()
    (root / 'data/private.txt').write_text('private data')
    wheels = tmp_path / 'wheelhouse'
    wheels.mkdir()
    wheel(wheels / 'bundle_probe-1.0-py3-none-any.whl')
    output = tmp_path / 'bundle.zip'
    bundle.build(root, wheels, output)
    with zipfile.ZipFile(output) as archive:
        assert 'LinkScribe/data/private.txt' not in archive.namelist()
        assert archive.read('LinkScribe/app.py') == b'fixture\n'
        archive.extractall(tmp_path / 'extracted')
    return tmp_path / 'extracted/LinkScribe'


def test_actual_offline_install_and_existing_environment_preserved(candidate, monkeypatch):
    monkeypatch.setenv('PIP_INDEX_URL', 'http://127.0.0.1:1/should-not-be-used')
    monkeypatch.setenv('PIP_TARGET', str(candidate / 'unexpected-target'))
    python = bundle.install(candidate)
    assert subprocess.check_output([str(python), '-c', 'import bundle_probe; print(bundle_probe.VALUE)']).strip() == b'42'
    assert not (candidate / 'unexpected-target').exists()
    marker = candidate / '.venv/preserve.txt'
    marker.write_text('keep')
    with pytest.raises(FileExistsError):
        bundle.install(candidate)
    assert marker.read_text() == 'keep'


def test_tampered_wheel_rejected_before_install(candidate):
    next((candidate / 'wheels').iterdir()).write_bytes(b'changed')
    with pytest.raises(ValueError, match='integrity'):
        bundle.install(candidate)
    assert not (candidate / '.venv').exists()


def test_wrong_target_rejected_before_install(candidate):
    manifest_path = candidate / bundle.MANIFEST
    manifest = json.loads(manifest_path.read_text())
    manifest['target']['python'] = [0, 0]
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError, match='Python minor'):
        bundle.install(candidate)
    assert not (candidate / '.venv').exists()


def test_unexpected_wheel_rejected(candidate):
    wheel(candidate / 'wheels/other-1.0-py3-none-any.whl')
    with pytest.raises(ValueError, match='Unexpected'):
        bundle.install(candidate)


def test_incomplete_dependencies_remove_only_new_environment(candidate):
    requirements = candidate / 'requirements.txt'
    requirements.write_text('nonexistent-offline-fixture==1.0\n')
    manifest_path = candidate / bundle.MANIFEST
    manifest = json.loads(manifest_path.read_text())
    manifest['files']['requirements.txt'] = bundle.digest(requirements)
    manifest_path.write_text(json.dumps(manifest))
    (candidate / 'data').mkdir()
    (candidate / 'data/preserve.txt').write_text('keep')
    with pytest.raises(subprocess.CalledProcessError):
        bundle.install(candidate)
    assert not (candidate / '.venv').exists()
    assert (candidate / 'data/preserve.txt').read_text() == 'keep'


def test_checked_extract_preserves_existing_destination(candidate, tmp_path):
    dest = tmp_path / 'checked'
    bundle.extract(tmp_path / 'bundle.zip', dest)
    assert bundle.verify(dest)
    (dest / 'preserve.txt').write_text('keep')
    with pytest.raises(FileExistsError):
        bundle.extract(tmp_path / 'bundle.zip', dest)
    assert (dest / 'preserve.txt').read_text() == 'keep'


@pytest.mark.parametrize('defect', ['traversal', 'duplicate', 'symlink', 'corruption', 'missing', 'wrong_target'])
def test_checked_extract_rejects_malformed_archive(candidate, tmp_path, defect):
    source = tmp_path / 'bundle.zip'
    broken = tmp_path / 'broken.zip'
    with zipfile.ZipFile(source) as src, zipfile.ZipFile(broken, 'w') as dst:
        for entry in src.infolist():
            value = src.read(entry)
            if entry.filename == 'LinkScribe/app.py':
                if defect == 'missing':
                    continue
                if defect == 'corruption':
                    value = b'changed'
                if defect == 'symlink':
                    entry.create_system = 3
                    entry.external_attr = 0o120777 << 16
            if entry.filename == 'LinkScribe/' + bundle.MANIFEST and defect == 'wrong_target':
                manifest = json.loads(value)
                manifest['target']['python'] = [0, 0]
                value = json.dumps(manifest)
            dst.writestr(entry, value)
        if defect == 'traversal':
            dst.writestr('LinkScribe/../outside.txt', 'bad')
        if defect == 'duplicate':
            with pytest.warns(UserWarning, match='Duplicate name'):
                dst.writestr('LinkScribe/app.py', 'bad')
    dest = tmp_path / 'checked'
    with pytest.raises(ValueError):
        bundle.extract(broken, dest)
    assert not dest.exists()
    assert not (tmp_path / 'outside.txt').exists()


def _change_inventory(candidate, requirements, dependencies):
    """Use actual installable wheels, not a mocked pip resolver."""
    manifest_path = candidate / bundle.MANIFEST
    manifest = json.loads(manifest_path.read_text())
    (candidate / 'requirements.txt').write_text(requirements)
    manifest['files']['requirements.txt'] = bundle.digest(candidate / 'requirements.txt')
    for name, metadata in dependencies.items():
        project = name.replace('-', '_')
        path = candidate / 'wheels' / f'{project}-1.0-py3-none-any.whl'
        info = project + '-1.0.dist-info/'
        with zipfile.ZipFile(path, 'w') as archive:
            archive.writestr(project + '.py', 'VALUE = 42\n')
            archive.writestr(info + 'METADATA', f'Metadata-Version: 2.1\nName: {name}\nVersion: 1.0\n' + metadata)
            archive.writestr(info + 'WHEEL', 'Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
            archive.writestr(info + 'RECORD', '\n'.join(member + ',,' for member in archive.namelist()) + '\n' + info + 'RECORD,,\n')
        manifest['files']['wheels/' + path.name] = bundle.digest(path)
    manifest_path.write_text(json.dumps(manifest))


@pytest.mark.parametrize('mode', ['missing', 'nested-missing', 'present', 'unrequested', 'inactive-marker'])
def test_requested_extras_are_resolved_offline(candidate, mode):
    root = 'bundle-probe[default]==1.0\n' if mode != 'unrequested' else 'bundle-probe==1.0\n'
    dependency = 'extra-helper[deep]' if mode == 'nested-missing' else 'extra-helper'
    marker = ' and python_version < "3.0"' if mode == 'inactive-marker' else ''
    packages = {'bundle-probe': f'Provides-Extra: default\nRequires-Dist: {dependency}; extra == "default"{marker}\n'}
    if mode == 'nested-missing':
        packages['extra-helper'] = 'Provides-Extra: deep\nRequires-Dist: deep-helper; extra == "deep"\n'
    elif mode == 'present':
        packages['extra-helper'] = ''
    _change_inventory(candidate, root, packages)
    (candidate / 'data').mkdir()
    marker_path = candidate / 'data/preserve.txt'
    marker_path.write_text('keep')
    if mode in ('missing', 'nested-missing'):
        with pytest.raises(subprocess.CalledProcessError):
            bundle.install(candidate)
        assert not (candidate / '.venv').exists()
    else:
        python = bundle.install(candidate)
        module = 'extra_helper' if mode == 'present' else 'bundle_probe'
        assert subprocess.check_output([str(python), '-c', f'import {module}; print({module}.VALUE)']).strip() == b'42'
    assert marker_path.read_text() == 'keep'


@pytest.mark.parametrize('defect', ['root-url', 'root-index', 'root-include', 'wheel-url'])
def test_nonlocal_resolver_input_rejected_before_venv(candidate, monkeypatch, defect):
    root = 'bundle-probe==1.0\n'
    packages = {'bundle-probe': ''}
    if defect == 'root-url':
        root = 'bundle-probe @ https://example.invalid/probe.whl\n'
    elif defect == 'root-index':
        root += '--find-links https://example.invalid/\n'
    elif defect == 'root-include':
        root += '-r other-requirements.txt\n'
    else:
        packages['bundle-probe'] = 'Provides-Extra: default\nRequires-Dist: extra-helper @ https://example.invalid/helper.whl; extra == "default"\n'
        root = 'bundle-probe[default]==1.0\n'
    _change_inventory(candidate, root, packages)
    # Never attempt a remote dependency, including if this test is run on the parent.
    def forbidden(*args, **kwargs):
        pytest.fail('A subprocess was started before local-only admission')
    monkeypatch.setattr(bundle.subprocess, 'run', forbidden)
    with pytest.raises(ValueError, match='local'):
        bundle.install(candidate)
    assert not (candidate / '.venv').exists()
