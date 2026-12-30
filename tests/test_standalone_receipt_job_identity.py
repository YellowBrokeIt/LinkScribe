"""Byte-equivalent damaged job identities must not authorize media removal."""
import sqlite3

import pytest

import batch_store
import library


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def database(tmp_path, monkeypatch, request):
    path = tmp_path / 'library.sqlite3'
    with sqlite3.connect(path) as connection:
        connection.execute(f"PRAGMA encoding='{request.param}'")
        connection.execute('CREATE TABLE encoding_fixture (id INTEGER)')
    monkeypatch.setattr(library, 'DB_FILE', path)
    return request.param


def saved(identifier):
    library.save(identifier, 'owned', 'Ελληνικό κείμενο', 'el', 'local_audio_ai',
                 [{'start': 0, 'end': 1, 'text': 'Ελληνική απομαγνητοφώνηση'}])


def set_up(identifier, scenario, encoding):
    saved(identifier)
    if scenario != 'blob-only':
        assert library.reserve_submission('b' * 32, 'upload', identifier)
    else:
        assert library.reserve_submission('b' * 32, 'upload', identifier.encode(encoding))
    if scenario == 'receipt-twin':
        assert library.reserve_submission('c' * 32, 'link', identifier.encode(encoding))
    if scenario == 'batch-twin':
        batch_store.create('d' * 32, [dict(id=identifier, source='owned', title='Saved')], {})
        with library._transaction() as connection:
            connection.execute('UPDATE batch_queue_items SET job_id=? WHERE job_id=?',
                               (identifier.encode(encoding), identifier))
    if scenario == 'unrelated':
        assert library.reserve_submission('c' * 32, 'link', ('e' * 32).encode(encoding))
        batch_store.create('d' * 32, [dict(id='f' * 32, source='owned', title='Saved')], {})
        with library._transaction() as connection:
            connection.execute('UPDATE batch_queue_items SET job_id=? WHERE job_id=?',
                               (('f' * 32).encode(encoding), 'f' * 32))


def snapshot():
    with library._transaction() as connection:
        return [tuple(row) for row in connection.execute('''SELECT typeof(job_id), hex(job_id),
            typeof(request_key), hex(request_key), kind FROM submission_receipts ORDER BY request_key''')]


@pytest.mark.parametrize('storage_encoding', ['database', 'UTF-8'])
@pytest.mark.parametrize('scenario', ['valid', 'blob-only', 'receipt-twin', 'batch-twin', 'unrelated'])
def test_receipt_requires_unambiguous_native_job_identity(database, storage_encoding, scenario):
    identifier = 'a' * 32
    set_up(identifier, scenario, database if storage_encoding == 'database' else storage_encoding)
    before = snapshot()
    record = library.get(identifier)
    assert batch_store.has_saved_standalone_receipt(identifier) is (scenario in {'valid', 'unrelated'})
    assert snapshot() == before
    assert library.get(identifier) == record


@pytest.mark.parametrize('scenario', ['valid', 'blob-only', 'receipt-twin', 'batch-twin', 'unrelated'])
def test_restart_preserves_media_for_ambiguous_jobs(database, scenario, tmp_path, monkeypatch):
    import app
    from fastapi.testclient import TestClient

    identifier = 'a' * 32
    set_up(identifier, scenario, database)
    if scenario in {'batch-twin', 'unrelated'}:
        # Isolate standalone cleanup from recovery of pending batch work.
        batch_store.mark_batch('d' * 32, 'done')
    before = snapshot()
    record = library.get(identifier)
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    directory = app.DATA_DIR / identifier
    directory.mkdir(parents=True)
    media = directory / 'input.wav'
    media.write_bytes(b'owned temporary audio')
    export = directory / 'transcript.txt'
    export.write_text('Retain this export', encoding='utf-8')
    for _ in range(2):
        with TestClient(app.app) as client:
            assert client.get('/health').status_code == 200
            assert media.exists() is (scenario not in {'valid', 'unrelated'})
            assert export.read_text(encoding='utf-8') == 'Retain this export'
            response = client.get('/api/library/' + identifier + '/download/txt')
            assert response.status_code == 200
            assert 'Ελληνική απομαγνητοφώνηση' in response.text
        assert snapshot() == before
        assert library.get(identifier) == record
