"""A saved same-ID record must also belong to the batch's original source."""
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library

FIRST = 'https://vimeo.com/12345671'
SECOND = 'https://vimeo.com/12345672'
OTHER = 'https://vimeo.com/12345679'
WRONG = [{'start': 0.0, 'end': 1.0, 'text': 'Unrelated recording.'}]
RIGHT = [{'start': 0.0, 'end': 1.0, 'text': 'Καλημέρα από τη σωστή πηγή.'}]
NOTICE = 'Saved transcript belongs to a different source; the library record was not changed.'


@pytest.fixture
def site(monkeypatch, tmp_path):
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app.pool, 'submit', lambda *args: None)
    yield TestClient(app.app)


def queue(client):
    response = client.post('/api/batch', data={
        'urls': FIRST + '\n' + SECOND, 'consent': 'true', 'mode': 'audio',
    })
    assert response.status_code == 200, response.text
    bid = response.json()['id']
    first, second = batch_store.get(bid)['jobs']
    return bid, first['id'], second['id']


def save(identifier, source, segments):
    library.save(identifier, source, 'Saved transcript', 'el', 'local_audio_ai', segments)


def change_source(identifier, source):
    with library._transaction() as db:
        db.execute('UPDATE transcripts SET source=? WHERE id=?', (source, identifier))


def assert_failed_projection(client, bid, first, second):
    view = client.get(f'/api/batches/{bid}').json()
    assert view['status'] == 'done' and view['completed'] == 2 and view['failed'] == 1
    assert view['jobs'][0]['status'] == 'error'
    assert view['jobs'][0]['error'] == NOTICE
    assert not view['jobs'][0]['library_id']
    assert view['jobs'][1]['library_id'] == second
    assert not view['failed_sources']
    history = next(row for row in client.get('/api/batches').json()['items'] if row['id'] == bid)
    assert history['failed'] == 1
    response = client.get(f'/api/batches/{bid}/download')
    assert response.status_code == 200, response.text
    with zipfile.ZipFile(io.BytesIO(response.content)) as archive:
        report = json.loads(archive.read('batch-report.json'))
        assert report['failed'] == 1
        assert report['items'][0]['error'] == NOTICE
        assert not report['items'][0]['library_id']
        assert not any(name.startswith('01_') for name in archive.namelist())
        second_json = next(name for name in archive.namelist() if name.startswith('02_') and name.endswith('/transcript.json'))
        assert json.loads(archive.read(second_json))['segments'] == RIGHT
    assert client.get(f'/api/library/{first}').json()['segments'] == WRONG


@pytest.mark.parametrize('state', ['queued', 'working', 'done'])
def test_restart_does_not_bind_same_id_from_another_source(site, monkeypatch, state):
    bid, first, second = queue(site)
    save(first, FIRST, WRONG)
    if state != 'queued':
        batch_store.mark_item(first, state, library_id=first if state == 'done' else '')
    change_source(first, OTHER)
    before = library.get(first)
    app.jobs.clear()
    app.batches.clear()
    processed = []

    def process(identifier, source, *args):
        processed.append(source.url)
        app._write_exports(identifier, RIGHT, 'el', 'local_audio_ai')

    monkeypatch.setattr(app, '_process_link', process)
    monkeypatch.setattr(app.pool, 'submit', lambda fn, *args: fn(*args))
    with TestClient(app.app) as restarted:
        assert processed == [SECOND]
        assert_failed_projection(restarted, bid, first, second)
        assert library.get(first) == before


def test_completed_history_and_archive_reject_wrong_source_without_writing(site):
    bid, first, second = queue(site)
    save(first, FIRST, WRONG)
    save(second, SECOND, RIGHT)
    for identifier in (first, second):
        assert batch_store.mark_item(identifier, 'done', library_id=identifier) == 'done'
    batch_store.mark_batch(bid, 'done')
    app.jobs.clear()
    app.batches.clear()
    change_source(first, OTHER)
    with library._transaction() as db:
        raw = tuple(db.execute('SELECT * FROM batch_queue_items WHERE job_id=?', (first,)).fetchone())
    before = library.get(first)
    assert_failed_projection(site, bid, first, second)
    with library._transaction() as db:
        assert tuple(db.execute('SELECT * FROM batch_queue_items WHERE job_id=?', (first,)).fetchone()) == raw
    assert library.get(first) == before


def test_acknowledgement_does_not_link_wrong_source(site):
    bid, first, _ = queue(site)
    save(first, OTHER, WRONG)
    before = library.get(first)
    assert batch_store.mark_item(first, 'done', library_id=first) == 'error'
    with library._transaction() as db:
        status, error, link = db.execute('SELECT status,error,library_id FROM batch_queue_items WHERE job_id=?', (first,)).fetchone()
    assert (status, error, link) == ('error', NOTICE, '')
    assert library.get(first) == before


def test_unrelated_journal_warning_cannot_hide_source_mismatch(site):
    bid, first, second = queue(site)
    save(first, FIRST, WRONG)
    save(second, SECOND, RIGHT)
    for identifier in (first, second):
        assert batch_store.mark_item(identifier, 'done', library_id=identifier) == 'done'
    batch_store.mark_batch(bid, 'done')
    app.jobs.clear()
    app.batches.clear()
    change_source(first, OTHER)
    with library._transaction() as db:
        db.execute("UPDATE batch_queue_items SET title=CAST(X'FF' AS TEXT) WHERE job_id=?", (first,))
    assert_failed_projection(site, bid, first, second)
