"""Large restore staging keeps the live library outside the validation phase."""
import hashlib
import io
import json
import sqlite3
import tempfile
import zipfile

import pytest

import library
import library_backup as backup


def record(identifier='a' * 32):
    return {'id': identifier, 'source': 'uploaded:clip.wav', 'title': 'Δοκιμή 🎙',
            'language': 'el', 'method': 'fixture', 'created_at': 10, 'updated_at': 11,
            'segments': [{'start': 0, 'end': 1.25, 'text': 'Γεια\nσου "{}[]" \\', 'speaker': 'Α'}],
            'translations': {'en': [{'start': 0, 'end': 1.25, 'text': 'Hello!'}]},
            'summary': {'summary': 'Greeting', 'key_points': ['Hello'],
                        'chapters': [{'start': 0, 'title': 'Αρχή'}]}}


def payload(records, version=2):
    # The version and format appear after records, as allowed by JSON.
    return json.dumps({'ignored': {'values': [1, '],}', None]}, 'records': records,
                       'version': version, 'format': backup.FORMAT}, ensure_ascii=False)


def archive(raw, count=1, version=2):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, 'w', compression=zipfile.ZIP_DEFLATED) as zipped:
        zipped.writestr('transcripts.json', raw)
        zipped.writestr('manifest.json', json.dumps({'format': backup.FORMAT, 'version': version,
                        'records': count, 'sha256': hashlib.sha256(raw).hexdigest()}))
    return stream.getvalue()


@pytest.fixture(autouse=True)
def database(monkeypatch, tmp_path):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')


@pytest.mark.parametrize('encoding', ['utf-8', 'utf-8-sig', 'utf-16', 'utf-16-le', 'utf-16-be',
                                      'utf-32', 'utf-32-le', 'utf-32-be'])
@pytest.mark.parametrize('version', [1, 2])
def test_legacy_encodings_and_reordered_document_fields(encoding, version):
    original = record()
    incoming = archive(payload([original], version).encode(encoding), version=version)
    assert backup.restore_backup(incoming)['imported'] == 1
    saved = library.get(original['id'])
    for key, value in original.items():
        assert saved[key] == value
    # Repeat import cannot overwrite local data.
    with library._transaction() as db:
        db.execute('UPDATE transcripts SET title=? WHERE id=?', ('Local edit', original['id']))
    assert backup.restore_backup(incoming)['already_present'] == 1
    assert library.get(original['id'])['title'] == 'Local edit'


@pytest.mark.parametrize('mutate', [
    lambda s: s + 'null',
    lambda s: s[:-1] + ',}',
    lambda s: s.replace('}], "version"', '},], "version"', 1),
    lambda s: s.replace('"version": 2', '"version": 2, "\\u0076ersion": 2'),
    lambda s: s[:-1] + ', "records": []}',
    lambda s: s[:-1] + ', "extra": {"x": 1, "x": 2}}',
    lambda s: s[:-1] + ', "extra": 1e9999}',
    lambda s: s[:-1] + ', "extra": NaN}',
    lambda s: s.replace('"version": 2', '"version": true'),
    lambda s: s.replace('"version": 2', '"version": 1'),
    lambda s: s.replace('"version": 2', '"other": 2'),
    lambda s: s.replace('"format":', '"ignored":'),
], ids=['trailing-data', 'trailing-object-comma', 'trailing-array-comma', 'escaped-duplicate-key',
        'duplicate-records', 'late-nested-duplicate', 'late-overflow', 'late-nan',
        'boolean-version', 'wrong-version', 'missing-version', 'duplicate-unknown'])
def test_bad_document_never_opens_live_library(monkeypatch, mutate):
    raw = payload([record()])
    damaged = mutate(raw)
    assert damaged != raw
    monkeypatch.setattr(library, '_connect', lambda: pytest.fail('Invalid restore touched live SQLite'))
    with pytest.raises(backup.BackupError):
        backup.restore_backup(archive(damaged.encode()))
    assert not library.DB_FILE.exists()


def test_staging_closed_after_success_and_late_validation_failure(monkeypatch):
    opened = []
    real = tempfile.TemporaryFile

    def tracked(*args, **kwargs):
        file = real(*args, **kwargs)
        opened.append(file)
        return file

    monkeypatch.setattr(backup.tempfile, 'TemporaryFile', tracked)
    good = record()
    assert backup.restore_backup(archive(payload([good]).encode()))['imported'] == 1
    assert opened and all(f.closed for f in opened)
    bad = record('b' * 32)
    bad['segments'] = []
    saved = library.get(good['id'])
    with monkeypatch.context() as patch:
        patch.setattr(library, '_connect', lambda: pytest.fail('Invalid final record reached live SQLite'))
        with pytest.raises(backup.BackupError):
            backup.restore_backup(archive(payload([good, bad]).encode(), 2))
    assert len(opened) == 2 and all(f.closed for f in opened)
    assert library.get(good['id']) == saved and library.get(bad['id']) is None


@pytest.mark.parametrize('failure', ['create', 'write', 'seek'])
def test_temporary_storage_failure_is_reported_without_db_access(monkeypatch, failure):
    opened = []

    class Broken(io.BytesIO):
        def write(self, data):
            if failure == 'write':
                raise OSError('synthetic disk full')
            return super().write(data)

        def seek(self, *args):
            if failure == 'seek':
                raise OSError('synthetic I/O failure')
            return super().seek(*args)

    def broken(*args, **kwargs):
        if failure == 'create':
            raise OSError('synthetic disk full')
        file = Broken()
        opened.append(file)
        return file

    monkeypatch.setattr(backup.tempfile, 'TemporaryFile', broken)
    monkeypatch.setattr(library, '_connect', lambda: pytest.fail('Failed staging touched live SQLite'))
    with pytest.raises(backup.BackupError, match='temporary storage.*No records were changed'):
        backup.restore_backup(archive(payload([record()]).encode()))
    assert all(f.closed for f in opened)
    assert not library.DB_FILE.exists()


def test_sqlite_failure_rolls_back_all_staged_rows(monkeypatch):
    # A real SQLite trigger aborts the second insertion, not the staging pass.
    with library._transaction() as db:
        db.execute("""CREATE TRIGGER reject_second BEFORE INSERT ON transcripts
                    WHEN NEW.id = 'bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb'
                    BEGIN SELECT RAISE(ABORT, 'synthetic write failure'); END""")
    real = tempfile.TemporaryFile
    opened = []

    def tracked(*args, **kwargs):
        file = real(*args, **kwargs)
        opened.append(file)
        return file

    monkeypatch.setattr(backup.tempfile, 'TemporaryFile', tracked)
    with pytest.raises(backup.BackupInconsistent, match='No records were changed') as failure:
        backup.restore_backup(archive(payload([record(), record('b' * 32)]).encode(), 2))
    assert isinstance(failure.value.__cause__, sqlite3.IntegrityError)
    assert 'synthetic write failure' in str(failure.value.__cause__)
    assert opened and all(f.closed for f in opened)
    assert library.get('a' * 32) is None and library.get('b' * 32) is None


@pytest.mark.parametrize('defect', ['short-write', 'truncated', 'changed', 'extra', 'read-error'])
def test_spool_integrity_failure_rolls_back_even_after_first_row(monkeypatch, defect):
    class Damaged(io.BytesIO):
        def write(self, data):
            if defect == 'short-write':
                return super().write(data[:-1])
            return super().write(data)

        def seek(self, offset, *args):
            if offset == 0:
                data = self.getvalue()
                first, second = data.splitlines(keepends=True)
                if defect == 'truncated':
                    data = first
                elif defect == 'changed':
                    data = first + second.replace(b'uploaded:clip.wav', b'uploaded:evil.wav')
                elif defect == 'extra':
                    data += first
                super().seek(0)
                super().truncate(0)
                super().write(data)
            return super().seek(offset, *args)

        def readline(self, *args):
            if defect == 'read-error' and self.tell() > 0:
                raise OSError('synthetic disk read failure')
            return super().readline(*args)

    staged = Damaged()
    monkeypatch.setattr(backup.tempfile, 'TemporaryFile', lambda **kwargs: staged)
    with pytest.raises(backup.BackupError, match='No records were changed'):
        backup.restore_backup(archive(payload([record(), record('b' * 32)]).encode(), 2))
    assert staged.closed
    assert library.get('a' * 32) is None and library.get('b' * 32) is None


@pytest.mark.parametrize('bad_line', [
    b'null\n', b'[]\n', b'{}\n',
    b'[' + b'null,' * 12 + b'null]\n',
    b'[' + b'[],' * 12 + b'[]]\n',
    b'["' + b'\\ud800' + b'",' + b'"x",' * 10 + b'1.0,2.0]\n',
    b'[' + b'"x",' * 11 + b'1e9999,2.0]\n',
    b'[' + b'"x",' * 11 + b'9223372036854775808,2.0]\n',
], ids=['null', 'empty-array', 'object', 'null-bindings', 'nested-bindings',
        'unpaired-surrogate', 'nonfinite-time', 'overflow-binding'])
def test_spool_malformed_binding_returns_backup_error(monkeypatch, bad_line):
    class Damaged(io.BytesIO):
        def seek(self, offset, *args):
            if offset == 0:
                first, _ = self.getvalue().splitlines(keepends=True)
                super().seek(0)
                super().truncate(0)
                super().write(first + bad_line)
            return super().seek(offset, *args)

    staged = Damaged()
    monkeypatch.setattr(backup.tempfile, 'TemporaryFile', lambda **kwargs: staged)
    with pytest.raises(backup.BackupError, match='No records were changed'):
        backup.restore_backup(archive(payload([record(), record('b' * 32)]).encode(), 2))
    assert staged.closed
    assert library.get('a' * 32) is None and library.get('b' * 32) is None
