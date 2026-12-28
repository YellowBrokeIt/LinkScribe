"""Offline requirements must not resolve environment-expanded or external files."""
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


@pytest.fixture
def candidate(tmp_path):
    root = tmp_path / 'bundle'
    root.mkdir()
    for name in bundle.RUNTIME:
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text('fixture\n')
    wheels = root / 'wheels'
    wheels.mkdir()
    wheel = wheels / 'bundle_probe-1.0-py3-none-any.whl'
    info = 'bundle_probe-1.0.dist-info/'
    with zipfile.ZipFile(wheel, 'w') as archive:
        archive.writestr('bundle_probe.py', 'VALUE = 42\n')
        archive.writestr(info + 'METADATA', 'Metadata-Version: 2.1\nName: bundle-probe\nVersion: 1.0\nProvides-Extra: default\n')
        archive.writestr(info + 'WHEEL', 'Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
        archive.writestr(info + 'RECORD', '\n'.join(name + ',,' for name in archive.namelist()) + '\n' + info + 'RECORD,,\n')
    return root


def _manifest(root, requirements):
    (root / 'requirements.txt').write_text(requirements, encoding='utf-8')
    names = list(bundle.RUNTIME) + ['wheels/' + p.name for p in (root / 'wheels').iterdir()]
    manifest = {'format': 1, 'commit': 'a' * 40, 'target': bundle.target(),
                'files': {name: bundle.digest(root / name) for name in names}}
    (root / bundle.MANIFEST).write_text(json.dumps(manifest), encoding='utf-8')


@pytest.mark.parametrize('requirements', [
    'bundle-probe${LINKSCRIBE_TEST_SUFFIX}\n',
    'bundle-probe==${LINKSCRIBE_TEST_VERSION}\n',
    'bundle-probe; python_version == "${LINKSCRIBE_TEST_VERSION}"\n',
    'bundle_probe-1.0-py3-none-any.whl\n',
    'bundle_probe-1.0-py3-none-any.whl[default]; python_version >= "3"\n',
    'local-source.tar.gz\n',
    'local-source.ZIP[default]\n',
    'bundle_probe-1.0+local-py3-none-any.whl[default]\n',
    'bundle-probe#not-a-comment\n',
    'bundle-probe @ https://example.invalid/probe.whl\n',
    'bundle-probe\n-r other.txt\n',
])
def test_nonlocal_or_ambiguous_requirements_rejected_before_venv(candidate, monkeypatch, requirements):
    monkeypatch.setenv('LINKSCRIBE_TEST_SUFFIX', ' @ https://example.invalid/probe.whl')
    monkeypatch.setenv('LINKSCRIBE_TEST_VERSION', '1.0')
    _manifest(candidate, requirements)
    # Rejection must occur before creating a venv or attempting any pip request.
    def forbidden(*args, **kwargs):
        pytest.fail('A subprocess was started before local-only admission')
    monkeypatch.setattr(bundle.subprocess, 'run', forbidden)
    with pytest.raises(ValueError, match='local named package'):
        bundle.install(candidate)
    assert not (candidate / '.venv').exists()


@pytest.mark.parametrize('requirements', [
    'bundle-probe>=1.0,<2\n',
    'bundle-probe[default]==1.0; python_version >= "3.11"\n',
    'bundle-probe==1.0 # ${UNUSED} https://example.invalid/\n',
    '# ${UNUSED}\nbundle-probe==1.0\n',
    'package.whl==1.0\n',
    'package.tar.gz>=1.0\n',
    'bundle-probe; platform_version == "x#y"\n',
])
def test_named_requirements_preserved(candidate, requirements):
    _manifest(candidate, requirements)
    bundle._local_requirements_only(candidate, bundle.verify(candidate))


def test_real_offline_install_with_extras_marker_and_comment(candidate, monkeypatch):
    _manifest(candidate, 'bundle-probe[default]==1.0; python_version >= "3.11" # ${UNUSED}\n')
    monkeypatch.setenv('UNUSED', ' @ https://example.invalid/probe.whl')
    monkeypatch.setenv('PIP_INDEX_URL', 'http://127.0.0.1:1/should-not-be-used')
    python = bundle.install(candidate)
    assert subprocess.check_output([str(python), '-c', 'import bundle_probe; print(bundle_probe.VALUE)']).strip() == b'42'
    marker = candidate / '.venv/preserve.txt'
    marker.write_text('keep')
    with pytest.raises(FileExistsError):
        bundle.install(candidate)
    assert marker.read_text() == 'keep'


def _external_wheel(tmp_path):
    wheel = tmp_path / 'outside_probe-1.0-py3-none-any.whl'
    info = 'outside_probe-1.0.dist-info/'
    with zipfile.ZipFile(wheel, 'w') as archive:
        archive.writestr('outside_probe.py', 'VALUE = 99\n')
        archive.writestr(info + 'METADATA', 'Metadata-Version: 2.1\nName: outside-probe\nVersion: 1.0\n')
        archive.writestr(info + 'WHEEL', 'Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n')
        archive.writestr(info + 'RECORD', '\n'.join(name + ',,' for name in archive.namelist()) + '\n' + info + 'RECORD,,\n')
    return wheel


@pytest.mark.parametrize('mode', ['bare', 'expanded-file-url'])
def test_real_local_unbundled_requirement_cannot_report_success(candidate, tmp_path, monkeypatch, mode):
    wheel = _external_wheel(tmp_path)
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv('LINKSCRIBE_LOCAL_REF', ' @ ' + wheel.as_uri())
    requirement = wheel.name if mode == 'bare' else 'outside-probe${LINKSCRIBE_LOCAL_REF}'
    _manifest(candidate, requirement + '\n')
    with pytest.raises(ValueError, match='local named package'):
        bundle.install(candidate)
    assert not (candidate / '.venv').exists()
    assert wheel.is_file()


def test_successful_dry_run_with_pending_install_is_rejected(candidate, tmp_path, monkeypatch):
    wheel = _external_wheel(tmp_path)
    monkeypatch.chdir(tmp_path)
    _manifest(candidate, wheel.name + '\n')
    # Deliberately bypass only the lexical guard to independently exercise the
    # actual pip dry-run result; the external fixture is local and never installed.
    monkeypatch.setattr(bundle, '_local_requirements_only', lambda *args: None)
    with pytest.raises(ValueError, match='would install missing packages'):
        bundle.install(candidate)
    assert not (candidate / '.venv').exists()
    assert wheel.is_file()
