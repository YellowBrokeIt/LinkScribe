"""A refused local edit must never leave the library and batch journal apart."""
import sqlite3

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app
import batch_store
import library

ID = 'a' * 32
OTHER = 'b' * 32
SOURCE = 'https://vimeo.com/12345671'
SEGMENTS = [{'start': 0, 'end': 1, 'text': 'Παλαιό κείμενο', 'speaker': 'A'}]


@pytest.fixture
def site(tmp_path, monkeypatch):
    path = tmp_path / 'library.sqlite3'
    monkeypatch.setattr(library, 'DB_FILE', path)
    monkeypatch.setattr(app, 'jobs', {})
    for identifier in (ID, OTHER):
        library.save(identifier, SOURCE, 'Original', 'el', 'local_audio_ai', SEGMENTS)
    batch_store.create('c' * 32, [{'id': ID, 'source': SOURCE, 'title': 'Original'}], {})
    batch_store.mark_item(ID, 'done', library_id=ID)
    batch_store.mark_batch('c' * 32, 'done')
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE audit (title TEXT)')
    application = FastAPI()
    application.put('/api/library/{item_id}')(app.edit_library_item)
    return path, TestClient(application)


def snapshot(path):
    with sqlite3.connect(path) as db:
        return tuple(db.execute('SELECT * FROM ' + table + ' ORDER BY 1').fetchall()
                     for table in ('transcripts', 'batch_queue', 'batch_queue_items', 'audit'))


def edit(client, changed):
    return client.put('/api/library/' + ID, json={
        'title': 'Νέος τίτλος', 'expected_updated_at': library.get(ID)['updated_at'],
        'segments': [{'text': 'Νέο κείμενο' if changed else SEGMENTS[0]['text'], 'speaker': 'A'}],
    })


@pytest.mark.parametrize('changed', [False, True])
@pytest.mark.parametrize('fault', ['source-ignore', 'journal-ignore', 'source-rewrite', 'other-delete', 'journal-rewrite', 'audit-ignore', 'nested'])
def test_refused_edit_rolls_back_both_records(site, changed, fault):
    path, client = site
    definitions = {
        'source-ignore': 'BEFORE UPDATE ON transcripts BEGIN SELECT RAISE(IGNORE); END',
        'journal-ignore': 'BEFORE UPDATE ON batch_queue_items BEGIN SELECT RAISE(IGNORE); END',
        'source-rewrite': "AFTER UPDATE ON transcripts BEGIN UPDATE transcripts SET title='Wrong' WHERE id=NEW.id; END",
        'other-delete': "AFTER UPDATE ON transcripts BEGIN DELETE FROM transcripts WHERE id<>NEW.id; END",
        'journal-rewrite': "AFTER UPDATE ON batch_queue_items BEGIN UPDATE batch_queue_items SET title='Wrong' WHERE job_id=NEW.job_id; END",
        'audit-ignore': 'BEFORE UPDATE ON transcripts BEGIN INSERT INTO audit VALUES(NEW.title); SELECT RAISE(IGNORE); END',
        'nested': 'AFTER UPDATE ON transcripts BEGIN INSERT INTO audit VALUES(NEW.title); END',
    }
    with sqlite3.connect(path) as db:
        db.execute('CREATE TRIGGER broken ' + definitions[fault])
        if fault == 'nested':
            db.execute("CREATE TRIGGER nested_fault AFTER INSERT ON audit BEGIN UPDATE batch_queue SET status='error'; END")
    before = snapshot(path)
    response = edit(client, changed)
    assert response.status_code == 409, response.text
    assert snapshot(path) == before


@pytest.mark.parametrize('changed', [False, True])
def test_ordinary_audit_and_unlinked_edits_still_work(site, changed):
    path, client = site
    with sqlite3.connect(path) as db:
        db.execute('CREATE TRIGGER audit_edit AFTER UPDATE ON transcripts BEGIN INSERT INTO audit VALUES(NEW.title); END')
    response = edit(client, changed)
    assert response.status_code == 200, response.text
    saved = library.get(ID)
    assert saved['title'] == 'Νέος τίτλος'
    assert saved['segments'][0]['text'] == ('Νέο κείμενο' if changed else SEGMENTS[0]['text'])
    with sqlite3.connect(path) as db:
        assert db.execute('SELECT title,updated_at FROM batch_queue_items').fetchone() == (saved['title'], saved['updated_at'])
        assert db.execute('SELECT title FROM audit').fetchall() == [(saved['title'],)]
        db.execute('DELETE FROM batch_queue_items')
    assert edit(client, changed).status_code == 200
    assert library.get(OTHER)['title'] == 'Original'
