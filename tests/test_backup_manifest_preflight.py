"""Reject impossible backup manifests before expanding transcript data."""
import hashlib
import io
import json
import zipfile

import pytest
import library_backup as backup


def _archive(manifest_changes=None, *, version=2, codec=zipfile.ZIP_DEFLATED):
    payload = json.dumps({'format': backup.FORMAT, 'version': version, 'records': []},
                         ensure_ascii=False).encode('utf-8')
    manifest = {'format': backup.FORMAT, 'version': version, 'records': 0,
                'sha256': hashlib.sha256(payload).hexdigest()}
    if manifest_changes:
        manifest.update(manifest_changes)
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', compression=codec) as archive:
        archive.writestr('manifest.json', json.dumps(manifest))
        archive.writestr('transcripts.json', payload)
    return out.getvalue()


@pytest.mark.parametrize('changes', [
    {'format': 'other'}, {'version': 99}, {'version': True},
    {'records': -1}, {'records': True}, {'records': 200001},
    {'sha256': None}, {'sha256': 'x' * 64}, {'sha256': 'a' * 63},
    {'sha256': 'A' * 64}, {'sha256': 'a' * 64 + '\n'},
])
def test_invalid_manifest_does_not_read_payload(monkeypatch, changes):
    data = _archive(changes)
    original = backup._read_bounded_zip_member
    names = []
    def observed(archive, info, stream):
        names.append(info.filename)
        return original(archive, info, stream)
    monkeypatch.setattr(backup, '_read_bounded_zip_member', observed)
    with pytest.raises(backup.BackupError):
        backup.restore_backup_file(io.BytesIO(data))
    assert names == ['manifest.json']


@pytest.mark.parametrize('version', [1, 2])
@pytest.mark.parametrize('codec', [zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED])
def test_valid_manifest_reaches_staging(monkeypatch, version, codec):
    class ReachedStaging(Exception):
        pass
    def stage(text, manifest, staging):
        assert json.loads(text) == {'format': backup.FORMAT, 'version': version, 'records': []}
        assert manifest['records'] == 0
        assert staging.tell() == 0
        raise ReachedStaging
    monkeypatch.setattr(backup, '_stage_restore_records', stage)
    with pytest.raises(ReachedStaging):
        backup.restore_backup_file(io.BytesIO(_archive(version=version, codec=codec)))


def test_well_formed_but_wrong_digest_still_rejected(monkeypatch):
    def forbidden(*args):
        pytest.fail('checksum mismatch reached staging')
    monkeypatch.setattr(backup, '_stage_restore_records', forbidden)
    with pytest.raises(backup.BackupError, match='format or checksum'):
        backup.restore_backup_file(io.BytesIO(_archive({'sha256': '0' * 64})))
