"""The isolated Marian context trial must survive both distribution paths."""
import hashlib
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import zipfile

import pytest

ROOT = Path(__file__).resolve().parents[1]
HELPER = 'marian_context_agreement.py'
SOURCE_FILES = ('start_linux.sh', 'requirements.txt', 'app.py', 'asr_timing.py',
                'asr_coverage_review.py', 'static/index.html', 'launch.sh',
                'desktop_launcher.py', 'marian_translation.py', HELPER)


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


bundle = load('package_inventory_bundle', ROOT / 'distribution/linux_bundle.py')
source = load('package_inventory_source', ROOT / 'tests/smoke_candidate_install.py')


@pytest.fixture
def offline(tmp_path):
    if sys.platform != 'linux':
        pytest.skip('Linux bundle format')
    root = tmp_path / 'checkout'
    root.mkdir()
    for name in set(bundle.RUNTIME) | {HELPER}:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('fixture\n', encoding='utf-8')
    # Use the actual helper bytes and the real import contract, without native models.
    (root / HELPER).write_bytes((ROOT / HELPER).read_bytes())
    (root / 'marian_translation.py').write_text(
        'from marian_context_agreement import reconcile_subject\n', encoding='utf-8')
    for args in (['init', '-q'], ['add', '.'],
                 ['-c', 'user.name=Fixture', '-c', 'user.email=fixture@example.invalid',
                  'commit', '-qm', 'fixture']):
        subprocess.run(['git', '-C', str(root), *args], check=True)
    wheelhouse = tmp_path / 'wheels'
    wheelhouse.mkdir()
    # Only the packaging layer is exercised; no pip installation is claimed.
    with zipfile.ZipFile(wheelhouse / 'probe-1.0-py3-none-any.whl', 'w') as archive:
        archive.writestr('probe.py', 'VALUE = 1\n')
    archive_path = tmp_path / 'offline.zip'
    bundle.build(root, wheelhouse, archive_path)
    return archive_path


def test_offline_bundle_imports_helper_from_extracted_files(offline, tmp_path):
    dest = tmp_path / 'extracted'
    bundle.extract(offline, dest)
    assert bundle.verify(dest)
    # Isolated Python process; explicitly add only the extracted source directory.
    result = subprocess.run([sys.executable, '-I', '-c',
                             'import sys; sys.path.insert(0, sys.argv[1]); '
                             'from marian_translation import reconcile_subject; '
                             'assert callable(reconcile_subject)', str(dest)],
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert (dest / HELPER).read_bytes() == (ROOT / HELPER).read_bytes()


def test_offline_missing_helper_rejected_even_with_matching_manifest(offline, tmp_path):
    broken = tmp_path / 'broken.zip'
    prefix = 'LinkScribe/'
    with zipfile.ZipFile(offline) as src, zipfile.ZipFile(broken, 'w') as dst:
        for entry in src.infolist():
            if entry.filename == prefix + HELPER:
                continue
            data = src.read(entry)
            if entry.filename == prefix + bundle.MANIFEST:
                manifest = json.loads(data)
                manifest['files'].pop(HELPER, None)
                data = json.dumps(manifest)
            dst.writestr(entry, data)
    dest = tmp_path / 'rejected'
    with pytest.raises(ValueError, match='missing bundle archive members'):
        bundle.extract(broken, dest)
    assert not dest.exists()


@pytest.mark.parametrize('missing', [None, 'marian_translation.py', HELPER])
def test_source_archive_requires_both_marian_modules(tmp_path, missing):
    artifact = tmp_path / 'artifact'
    artifact.mkdir()
    dest = tmp_path / 'source'
    dest.mkdir()
    commit = 'a' * 40
    repo = 'owner/LinkScribe'
    archive_path = artifact / source.ARCHIVE_NAME
    with zipfile.ZipFile(archive_path, 'w') as archive:
        archive.comment = commit.encode('ascii')
        for name in SOURCE_FILES:
            if name != missing:
                archive.writestr('LinkScribe/' + name, 'fixture\n')
    (artifact / 'manifest.json').write_text(json.dumps({
        'repository': repo, 'commit': commit, 'artifact': source.ARCHIVE_NAME,
        'sha256': hashlib.sha256(archive_path.read_bytes()).hexdigest()}), encoding='utf-8')
    if missing:
        with pytest.raises(ValueError, match='missing required application files'):
            source.extract_candidate(artifact, dest, commit, repo)
        assert not list(dest.iterdir())
    else:
        result = source.extract_candidate(artifact, dest, commit, repo)
        assert result['members'] == len(SOURCE_FILES)
        assert (dest / 'LinkScribe' / HELPER).is_file()
