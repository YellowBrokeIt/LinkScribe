"""Cleanup authorization must not rely on SQLite text byte width or NUL truncation."""
import sqlite3

import pytest

import batch_store
import library


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def database(tmp_path, monkeypatch, request):
    path = tmp_path / 'library.sqlite3'
    with sqlite3.connect(path) as connection:
        connection.execute(f"PRAGMA encoding='{request.param}'")
        # Encoding is fixed only once a table has been created.
        connection.execute('CREATE TABLE encoding_fixture (id INTEGER)')
    monkeypatch.setattr(library, 'DB_FILE', path)
    with library._transaction() as connection:
        assert connection.execute('PRAGMA encoding').fetchone()[0] == request.param
    return path


@pytest.mark.parametrize('kind', ['upload', 'link'])
def test_valid_receipt_in_each_database_encoding(database, kind):
    identifier = 'a' * 32
    library.save(identifier, 'owned', 'Saved', 'en', 'local_audio_ai',
                 [{'start': 0, 'end': 1, 'text': 'Owned audio'}])
    assert library.reserve_submission('b' * 32, kind, identifier)
    assert batch_store.has_saved_standalone_receipt(identifier)
    assert library.get_submission('b' * 32) == {'kind': kind, 'id': identifier}


@pytest.mark.parametrize('key', [
    'b' * 15 + '\0' + 'x' * 16,  # exactly 32 UTF-8 bytes; GLOB stops at NUL
    'b' * 32 + '\0hidden',       # length(text) alone would accept this
    'b' * 31, 'b' * 33, 'B' * 32, 'é' * 32, b'b' * 32, None,
])
def test_invalid_receipt_never_authorizes_cleanup(database, key):
    identifier = 'a' * 32
    library.save(identifier, 'owned', 'Saved', 'en', 'local_audio_ai',
                 [{'start': 0, 'end': 1, 'text': 'Owned audio'}])
    assert library.reserve_submission(key, 'upload', identifier)
    assert not batch_store.has_saved_standalone_receipt(identifier)


@pytest.mark.parametrize('second_kind, second_key', [
    ('upload', 'c' * 32), ('link', 'c' * 32), ('batch', 'c' * 32),
    ('upload', None), ('link', 'damaged'),
])
def test_ambiguous_receipt_never_authorizes_cleanup(database, second_kind, second_key):
    identifier = 'a' * 32
    library.save(identifier, 'owned', 'Saved', 'en', 'local_audio_ai',
                 [{'start': 0, 'end': 1, 'text': 'Owned audio'}])
    assert library.reserve_submission('b' * 32, 'upload', identifier)
    assert library.reserve_submission(second_key, second_kind, identifier)
    assert not batch_store.has_saved_standalone_receipt(identifier)
    assert library.get_submission('b' * 32) == {'kind': 'upload', 'id': identifier}


def test_batch_membership_and_missing_transcript_remain_excluded(database):
    identifier = 'a' * 32
    assert library.reserve_submission('b' * 32, 'upload', identifier)
    assert not batch_store.has_saved_standalone_receipt(identifier)
    library.save(identifier, 'owned', 'Saved', 'en', 'local_audio_ai',
                 [{'start': 0, 'end': 1, 'text': 'Owned audio'}])
    batch_store.create('c' * 32, [dict(id=identifier, source='owned', title='Saved')], {})
    assert not batch_store.has_saved_standalone_receipt(identifier)


def test_malformed_text_bytes_never_authorize_cleanup(database):
    identifier = 'a' * 32
    library.save(identifier, 'owned', 'Saved', 'en', 'local_audio_ai',
                 [{'start': 0, 'end': 1, 'text': 'Owned audio'}])
    with library._transaction() as connection:
        library._submission_table(connection)
        encoding = connection.execute('PRAGMA encoding').fetchone()[0]
        # SQLite versions differ in how CAST on a BLOB with invalid UTF-8
        # transcodes to a UTF-16 database. Verify the actual stored key is
        # invalid before testing the cleanup authorization predicate.
        damaged = b'b' * 31 + b'\xff'
        connection.execute("INSERT INTO submission_receipts VALUES (CAST(? AS TEXT), 'upload', ?)",
                           (damaged, identifier))
        stored, storage = connection.execute(
            'SELECT CAST(request_key AS BLOB), typeof(request_key) FROM submission_receipts').fetchone()
        assert storage == 'text'
        if encoding == 'UTF-8':
            assert stored == damaged
        else:
            try:
                decoded = stored.decode(encoding, errors='strict')
            except UnicodeError:
                pass  # malformed native bytes must also be rejected
            else:
                assert len(decoded) != 32 or any(c not in '0123456789abcdef' for c in decoded)
    assert not batch_store.has_saved_standalone_receipt(identifier)


def test_startup_only_cleans_unambiguous_admitted_media(database, tmp_path, monkeypatch):
    import app
    from fastapi.testclient import TestClient

    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    saved = {}
    for i, (kind, key, extra) in enumerate([
        ('upload', 'b' * 32, None),
        ('link', 'c' * 32, None),
        ('upload', 'd' * 15 + '\0' + 'x' * 16, None),
        ('upload', 'e' * 32, 'f' * 32),
    ], 1):
        identifier = f'{i:032x}'
        library.save(identifier, 'owned', 'Ελληνικό κείμενο', 'el', 'local_audio_ai',
                     [{'start': 0, 'end': 1, 'text': 'Ελληνική απομαγνητοφώνηση'}])
        assert library.reserve_submission(key, kind, identifier)
        if extra:
            assert library.reserve_submission(extra, 'link', identifier)
        directory = app.DATA_DIR / identifier
        directory.mkdir(parents=True)
        media = directory / ('audio.wav' if kind == 'link' else 'input.wav')
        media.write_bytes(b'owned temporary audio')
        retained = directory / 'transcript.txt'
        retained.write_text('Retain this export', encoding='utf-8')
        saved[identifier] = (i <= 2, library.get(identifier), media, retained)
    with TestClient(app.app) as client:  # execute actual ASGI lifespan recovery
        assert client.get('/health').status_code == 200
        for identifier, (admitted, record, media, retained) in saved.items():
            assert media.exists() is not admitted
            assert retained.read_text(encoding='utf-8') == 'Retain this export'
            assert library.get(identifier) == record
            response = client.get('/api/library/' + identifier + '/download/txt')
            assert response.status_code == 200
            assert 'Ελληνική απομαγνητοφώνηση' in response.text
