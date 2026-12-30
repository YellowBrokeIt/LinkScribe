"""An independent restored record must not rewrite a different source's batch history."""
import sqlite3

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library
import library_backup

BATCH, ID, PEER = 'a' * 32, 'b' * 32, 'c' * 32
SOURCE = 'https://vimeo.com/12345671'
OTHER = 'https://vimeo.com/12345679'
PEER_SOURCE = 'https://vimeo.com/12345672'
SEGMENTS = [{'start': 0, 'end': 1, 'text': 'Παλαιό κείμενο'}]


def journal():
    with library._transaction() as db:
        return [tuple(row) for row in db.execute('SELECT * FROM batch_queue_items ORDER BY position')]


@pytest.mark.parametrize('encoding', ['UTF-8', 'UTF-16le', 'UTF-16be'])
@pytest.mark.parametrize('source_case', ['different', 'same', 'journal-blob', 'terminal-mismatch'])
@pytest.mark.parametrize('edit_text', [False, True])
def test_restored_edit_binds_exact_source(tmp_path, monkeypatch, encoding, source_case, edit_text):
    # Export an independent library, then restore into a destination which
    # already owns this job ID in a durable batch for a possibly different source.
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'origin.sqlite3')
    library.save(ID, OTHER if source_case == 'different' else SOURCE,
                 'Restored title', 'el', 'local_audio_ai', SEGMENTS)
    payload, count = library_backup.make_backup()
    assert count == 1
    destination = tmp_path / 'destination.sqlite3'
    with sqlite3.connect(destination) as db:
        db.execute(f"PRAGMA encoding='{encoding}'")
        db.execute('CREATE TABLE encoding_probe (value TEXT)')
    monkeypatch.setattr(library, 'DB_FILE', destination)
    monkeypatch.setattr(app, 'jobs', {})
    monkeypatch.setattr(app, 'batches', {})
    monkeypatch.setattr(app, 'DATA_DIR', tmp_path / 'jobs')
    batch_store.create(BATCH, [dict(id=ID, source=SOURCE, title='Original journal title'),
                               dict(id=PEER, source=PEER_SOURCE, title='Peer title')], {})
    library.save(PEER, PEER_SOURCE, 'Peer title', 'el', 'local_audio_ai', SEGMENTS)
    batch_store.mark_item(PEER, 'done', library_id=PEER)
    assert library_backup.restore_backup(payload) == {'total': 1, 'imported': 1, 'already_present': 0}
    if source_case == 'journal-blob':
        with library._transaction() as db:
            db.execute('UPDATE batch_queue_items SET source=? WHERE job_id=?', (SOURCE.encode(encoding), ID))
    elif source_case == 'terminal-mismatch':
        batch_store.mark_item(ID, 'error', error=batch_store.SOURCE_MISMATCH_ERROR)
    before = journal()
    record = library.get(ID)
    peer = library.get(PEER)
    client = TestClient(app.app)
    title = 'Νέος τίτλος'
    text = 'Νέο κείμενο' if edit_text else SEGMENTS[0]['text']
    response = client.put('/api/library/' + ID, json={'title': title,
        'expected_updated_at': record['updated_at'], 'segments': [{'text': text}]})
    assert response.status_code == 200, response.text
    revision = response.json()['updated_at']
    after = journal()
    assert after[1] == before[1]
    if source_case == 'same':
        assert after[0] == (*before[0][:4], title, *before[0][5:-1], revision)
    else:
        assert after[0] == before[0]
    assert library.get(PEER) == peer
    saved = library.get(ID)
    assert saved['title'] == title and saved['segments'][0]['text'] == text
    assert client.get('/api/library', params={'q': title}).json()['items'][0]['id'] == ID
    assert text in client.get('/api/library/' + ID + '/download/txt').text
    assert client.put('/api/library/' + ID, json={'title': 'Stale',
        'expected_updated_at': record['updated_at'], 'segments': [{'text': text}]}).status_code == 409
    assert journal() == after
