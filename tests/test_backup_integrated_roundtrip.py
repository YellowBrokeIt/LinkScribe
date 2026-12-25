"""Exercise the complete backup writer/reader with persistent bilingual SQLite rows."""
import hashlib
import io
import json
import sqlite3
import zipfile

import pytest

import library
import library_backup as backup
from source_highlights import select_highlights


ENCODINGS = ('UTF-8', 'UTF-16le', 'UTF-16be')
IDS = ('1' * 32, '2' * 32)


def set_db(monkeypatch, path, encoding):
    with sqlite3.connect(path) as conn:
        conn.execute(f"PRAGMA encoding = '{encoding}'")
        # The encoding is persisted only after the first schema write.
        conn.execute('CREATE TABLE encoding_fixture (value TEXT)')
        conn.execute('DROP TABLE encoding_fixture')
    monkeypatch.setattr(library, 'DB_FILE', path)
    with library._transaction() as conn:
        assert conn.execute('PRAGMA encoding').fetchone()[0] == encoding


def save_fixture(identifier, title):
    segments = [
        {'start': 0.0, 'end': 1.5, 'text': 'Καλημέρα!  Bitcoin\nκόσμος.', 'speaker': 'Ομιλητής 1'},
        {'start': 1.5, 'end': 4.0, 'text': 'Three\titems, 5,000 sats.', 'speaker': 'Speaker 2'},
    ]
    translations = {
        'en': [dict(segments[0], text='Good morning! Bitcoin world.'), segments[1]],
        'el': [segments[0], dict(segments[1], text='Τρία αντικείμενα, 5.000 sat.')],
    }
    summary = {'summary': 'Καλημέρα — 5,000 sats.', 'key_points': ['Three items'],
               'chapters': [{'start': 0.0, 'title': 'Αρχή'}, {'start': 1.5, 'title': 'Items'}]}
    library.save(identifier, 'uploaded:δοκιμή.wav', title, 'el', 'whisper', segments,
                 translations, summary, {'model': 'small', 'warnings': ['Ελέγξτε την αναγνώριση']},
                 select_highlights(segments, 'el'))


def rows():
    with library._transaction() as conn:
        data = [dict(row) for row in conn.execute('SELECT * FROM transcripts ORDER BY id')]
    for row in data:
        for field in ('segments', 'translations', 'summary', 'processing_metadata', 'highlights'):
            if row[field] is not None:
                row[field] = json.loads(row[field])
    return data


class NonSeekable(io.BytesIO):
    def seekable(self):
        return False

    def seek(self, *args):
        raise OSError('stream is not seekable')


def pack(payload, manifest, mode='stored'):
    stream = NonSeekable() if mode.startswith('stream') else io.BytesIO()
    codec = zipfile.ZIP_STORED if mode == 'stored' else zipfile.ZIP_DEFLATED
    with zipfile.ZipFile(stream, 'w', compression=codec) as archive:
        for name, value in [('transcripts.json', payload), ('manifest.json', backup._encode(manifest))]:
            with archive.open(name, 'w', force_zip64=mode.endswith('zip64')) as member:
                member.write(value)
    return stream.getvalue()


def unpack(archive_bytes):
    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        assert archive.testzip() is None
        payload = archive.read('transcripts.json')
        manifest = json.loads(archive.read('manifest.json'))
    assert manifest['sha256'] == hashlib.sha256(payload).hexdigest()
    return payload, manifest


@pytest.mark.parametrize('encoding', ENCODINGS)
@pytest.mark.parametrize('mode', ['native', 'stored', 'stream', 'stream-zip64'])
def test_roundtrip_reopen_and_preserve_existing(monkeypatch, tmp_path, encoding, mode):
    set_db(monkeypatch, tmp_path / 'original.db', encoding)
    save_fixture(IDS[0], 'Πρώτο transcript')
    save_fixture(IDS[1], 'Δεύτερο transcript')
    expected = rows()
    assert all(row['highlights'] for row in expected)
    file = tmp_path / 'library.zip'
    with file.open('w+b') as destination:
        assert backup.write_backup(destination) == 2
    archive = file.read_bytes()
    payload, manifest = unpack(archive)
    if mode != 'native':
        archive = pack(payload, manifest, mode)
    set_db(monkeypatch, tmp_path / 'restored.db', encoding)
    # Simulate the destination already containing a separately edited record.
    save_fixture(IDS[0], 'My existing edit')
    existing = rows()[0]
    with io.BytesIO(archive) as source:
        assert backup.restore_backup_file(source) == {'total': 2, 'imported': 1, 'already_present': 1}
        assert not source.closed
    assert rows() == [existing, expected[1]]
    # Every reader creates and closes a fresh SQLite connection. Repeating the
    # restore after reopening must preserve both rows, including timestamps.
    assert backup.restore_backup(archive) == {'total': 2, 'imported': 0, 'already_present': 2}
    assert rows() == [existing, expected[1]]


@pytest.mark.parametrize('encoding', ENCODINGS)
@pytest.mark.parametrize('damage', ['excess-record', 'bad-highlight', 'bad-digest', 'duplicate-id'])
def test_bad_archive_does_not_change_any_row(monkeypatch, tmp_path, encoding, damage):
    set_db(monkeypatch, tmp_path / 'original.db', encoding)
    save_fixture(IDS[0], 'Original A')
    save_fixture(IDS[1], 'Original B')
    archive, count = backup.make_backup()
    assert count == 2
    payload, manifest = unpack(archive)
    document = json.loads(payload)
    if damage == 'excess-record':
        manifest['records'] = 1
    elif damage == 'bad-highlight':
        document['records'][1]['highlights']['excerpts'][0]['text'] += '!'
    elif damage == 'duplicate-id':
        document['records'][1]['id'] = IDS[0]
    payload = backup._encode(document)
    manifest['sha256'] = hashlib.sha256(payload).hexdigest() if damage != 'bad-digest' else '0' * 64
    malformed = pack(payload, manifest, 'stream-zip64')
    set_db(monkeypatch, tmp_path / 'restored.db', encoding)
    save_fixture('3' * 32, 'Unrelated existing record')
    existing = rows()
    with pytest.raises(backup.BackupError):
        backup.restore_backup(malformed)
    assert rows() == existing
    assert backup.restore_backup(archive) == {'total': 2, 'imported': 2, 'already_present': 0}
    assert len(rows()) == 3


def test_restore_counts_only_transcript_inserts(monkeypatch, tmp_path):
    set_db(monkeypatch, tmp_path / 'original.db', 'UTF-8')
    save_fixture(IDS[0], 'Original A')
    save_fixture(IDS[1], 'Original B')
    archive, _ = backup.make_backup()
    set_db(monkeypatch, tmp_path / 'restored.db', 'UTF-8')
    with library._transaction() as conn:
        conn.execute('CREATE TABLE restore_audit (transcript_id TEXT NOT NULL)')
        conn.execute('''CREATE TRIGGER record_insert AFTER INSERT ON transcripts
                     BEGIN INSERT INTO restore_audit VALUES (new.id); END''')
    assert backup.restore_backup(archive) == {'total': 2, 'imported': 2, 'already_present': 0}
    with library._transaction() as conn:
        assert conn.execute('SELECT count(*) FROM restore_audit').fetchone()[0] == 2
    assert backup.restore_backup(archive) == {'total': 2, 'imported': 0, 'already_present': 2}


def test_non_id_constraint_is_not_silently_reported_as_existing(monkeypatch, tmp_path):
    set_db(monkeypatch, tmp_path / 'original.db', 'UTF-8')
    save_fixture(IDS[0], 'Original A')
    save_fixture(IDS[1], 'Original B')
    archive, _ = backup.make_backup()
    set_db(monkeypatch, tmp_path / 'restored.db', 'UTF-8')
    save_fixture('3' * 32, 'Original B')
    with library._transaction() as conn:
        conn.execute('CREATE UNIQUE INDEX local_unique_titles ON transcripts(title)')
    existing = rows()
    with pytest.raises(backup.BackupInconsistent, match='No records were changed'):
        backup.restore_backup(archive)
    # The first valid insert must roll back when the second hits the index.
    assert rows() == existing


def test_destination_conflict_http_status(monkeypatch, tmp_path):
    from fastapi import FastAPI
    from fastapi.testclient import TestClient
    from app import import_library_backup

    set_db(monkeypatch, tmp_path / 'original.db', 'UTF-8')
    save_fixture(IDS[0], 'Original A')
    save_fixture(IDS[1], 'Original B')
    archive, _ = backup.make_backup()
    set_db(monkeypatch, tmp_path / 'restored.db', 'UTF-8')
    save_fixture('3' * 32, 'Original B')
    with library._transaction() as conn:
        conn.execute('CREATE UNIQUE INDEX local_unique_titles ON transcripts(title)')
    existing = rows()
    application = FastAPI()
    application.post('/api/library/restore')(import_library_backup)
    with TestClient(application) as client:
        response = client.post('/api/library/restore', files={'file': ('library.zip', archive, 'application/zip')})
        assert response.status_code == 409, response.text
        assert 'No records were changed' in response.json()['detail']
        assert rows() == existing
        # Malformed archives still receive the existing validation status.
        response = client.post('/api/library/restore', files={'file': ('broken.zip', b'bad', 'application/zip')})
        assert response.status_code == 400
        with library._transaction() as conn:
            conn.execute('DROP INDEX local_unique_titles')
        response = client.post('/api/library/restore', files={'file': ('library.zip', archive, 'application/zip')})
        assert response.status_code == 200
        assert response.json() == {'ok': True, 'total': 2, 'imported': 2, 'already_present': 0}
