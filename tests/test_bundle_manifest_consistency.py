"""A bundle must have the same unambiguous manifest on disk and in a ZIP."""
import json
import os
import subprocess
import sys
import zipfile

import pytest

from test_linux_bundle import bundle, candidate, pytestmark


@pytest.mark.parametrize('defect', ['list', 'commit-number', 'files-list', 'hash-number',
                                    'duplicate-key', 'duplicate-file', 'utf16', 'format-bool'])
def test_manifest_rejected_consistently(candidate, tmp_path, defect):
    path = candidate / bundle.MANIFEST
    good = json.loads(path.read_bytes())
    if defect == 'list':
        raw = b'[]'
    elif defect == 'duplicate-key':
        raw = ('{"format":0,' + json.dumps(good)[1:]).encode()
    elif defect == 'duplicate-file':
        raw = json.dumps(good).replace('"files": {', '"files": {"app.py":"bad",', 1).encode()
    elif defect == 'utf16':
        raw = json.dumps(good).encode('utf-16')
    else:
        if defect == 'commit-number':
            good['commit'] = 1
        elif defect == 'files-list':
            good['files'] = list(good['files'])
        elif defect == 'hash-number':
            good['files']['app.py'] = 1
        elif defect == 'format-bool':
            good['format'] = True
        raw = json.dumps(good).encode()
    path.write_bytes(raw)
    with pytest.raises(ValueError):
        bundle.verify(candidate)
    broken = tmp_path / 'malformed.zip'
    with zipfile.ZipFile(tmp_path / 'bundle.zip') as original, zipfile.ZipFile(broken, 'w') as archive:
        for entry in original.infolist():
            value = raw if entry.filename == 'LinkScribe/' + bundle.MANIFEST else original.read(entry)
            archive.writestr(entry.filename, value)
    dest = tmp_path / 'not-created'
    with pytest.raises(ValueError):
        bundle.extract(broken, dest)
    assert not dest.exists()


def test_symlink_manifest_rejected(candidate, tmp_path):
    path = candidate / bundle.MANIFEST
    outside = tmp_path / 'outside.json'
    path.rename(outside)
    path.symlink_to(outside)
    with pytest.raises(ValueError, match='manifest'):
        bundle.verify(candidate)
    assert outside.is_file()


def test_fifo_manifest_does_not_block(candidate):
    path = candidate / bundle.MANIFEST
    path.unlink()
    os.mkfifo(path)
    # Use a real child and an absolute timeout so the regression cannot hang pytest.
    script = ('import runpy,sys,pathlib; m=runpy.run_path(sys.argv[1]); '
              '\ntry: m["verify"](pathlib.Path(sys.argv[2]))'
              '\nexcept ValueError: sys.exit(0)'
              '\nelse: sys.exit(1)')
    result = subprocess.run([sys.executable, '-c', script, bundle.__file__, str(candidate)],
                            timeout=3, capture_output=True)
    assert result.returncode == 0, result.stderr
    assert path.exists()
