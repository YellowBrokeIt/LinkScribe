"""A corrupted item state must never silently become pending work."""
import sqlite3

import pytest
import batch_store
import library


@pytest.mark.parametrize('encoding', ['UTF-8', 'UTF-16le', 'UTF-16be'])
@pytest.mark.parametrize('storage', ['unknown-text', 'empty-text', 'valid-blob', 'invalid-blob'])
@pytest.mark.parametrize('operation', ['read', 'claim'])
def test_invalid_item_state_isolated(tmp_path, monkeypatch, encoding, storage, operation):
    db = tmp_path / 'journal.sqlite3'
    with sqlite3.connect(db) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute('CREATE TABLE encoding_probe(value TEXT)')
    monkeypatch.setattr(library, 'DB_FILE', db)
    items = [dict(id=str(n), source=f'https://vimeo.com/{12345670+n}', title='Ελληνικά 🙂')
             for n in range(3)]
    batch_store.create('bad', items[:2], {'mode': 'audio'})
    batch_store.create('good', items[2:], {'mode': 'audio'})
    original_bad, original_good = batch_store.get('bad'), batch_store.get('good')
    value = {'unknown-text': 'unexpected', 'empty-text': '',
             'valid-blob': 'done'.encode(encoding), 'invalid-blob': b'\xff'}[storage]
    with library._transaction() as conn:
        conn.execute('UPDATE batch_queue_items SET status=? WHERE job_id=?', (value, '0'))

    def snapshot():
        with library._transaction() as conn:
            return [tuple(row) for row in conn.execute('''SELECT job_id, typeof(status), hex(status),
                source, title, error, library_id, updated_at FROM batch_queue_items ORDER BY job_id''')]

    before = snapshot()
    if operation == 'claim':
        with pytest.raises(ValueError, match='stored item data was not changed'):
            batch_store.claim_item('0')
    else:
        expected = {**original_bad, 'jobs': [
            {**original_bad['jobs'][0], 'status': 'error', 'error': batch_store.UNREADABLE_ITEM_METADATA,
             'journal_warning': batch_store.UNREADABLE_ITEM_METADATA}, original_bad['jobs'][1]]}
        assert batch_store.get('bad') == expected
        assert batch_store.get('good') == original_good
        for read in (batch_store.recent, batch_store.unfinished):
            assert {b['id']: b for b in read()} == {'bad': expected, 'good': original_good}
        with batch_store.archive_snapshot('bad') as (stored, _):
            assert stored == expected
    assert snapshot() == before


def test_invalid_utf8_text_state(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'journal.sqlite3')
    batch_store.create('batch', [dict(id='job', source='https://vimeo.com/12345678', title='Title')], {})
    with library._transaction() as conn:
        conn.execute("UPDATE batch_queue_items SET status=CAST(X'FF' AS TEXT) WHERE job_id='job'")
    item = batch_store.get('batch')['jobs'][0]
    assert item['status'] == 'error'
    assert item['journal_warning'] == batch_store.UNREADABLE_ITEM_METADATA
    with pytest.raises(ValueError):
        batch_store.claim_item('job')
    with library._transaction() as conn:
        assert tuple(conn.execute("SELECT typeof(status), hex(status) FROM batch_queue_items").fetchone()) == ('text', 'FF')


@pytest.mark.parametrize('status', ['queued', 'working', 'done', 'error'])
def test_healthy_states(tmp_path, monkeypatch, status):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'journal.sqlite3')
    batch_store.create('batch', [dict(id='job', source='https://vimeo.com/12345678', title='Title')], {})
    with library._transaction() as conn:
        conn.execute('UPDATE batch_queue_items SET status=? WHERE job_id=?', (status, 'job'))
    item = batch_store.get('batch')['jobs'][0]
    assert item['status'] == status
    assert 'journal_warning' not in item
    result = batch_store.claim_item('job')
    if status in {'done', 'error'}:
        assert result == {'status': status, 'error': ''}
    else:
        assert result is None
        assert batch_store.get('batch')['jobs'][0]['status'] == 'working'
