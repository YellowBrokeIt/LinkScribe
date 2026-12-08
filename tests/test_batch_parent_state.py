"""Damaged parent batch status must not abort history or be silently rewritten."""
import sqlite3

import pytest
import batch_store
import library


@pytest.mark.parametrize('encoding', ['UTF-8', 'UTF-16le', 'UTF-16be'])
@pytest.mark.parametrize('storage', ['unknown-text', 'empty-text', 'queued-blob', 'invalid-blob'])
@pytest.mark.parametrize('operation', ['read', 'write'])
def test_invalid_parent_state(tmp_path, monkeypatch, encoding, storage, operation):
    db = tmp_path / 'journal.sqlite3'
    with sqlite3.connect(db) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute('CREATE TABLE encoding_probe(value TEXT)')
    monkeypatch.setattr(library, 'DB_FILE', db)
    for name in ('bad', 'good'):
        batch_store.create(name, [dict(id=name, source='https://vimeo.com/12345678', title='Ελληνικά 🙂')], {})
    original_bad, original_good = batch_store.get('bad'), batch_store.get('good')
    value = {'unknown-text': 'unexpected', 'empty-text': '',
             'queued-blob': 'queued'.encode(encoding), 'invalid-blob': b'\xff'}[storage]
    with library._transaction() as conn:
        conn.execute('UPDATE batch_queue SET status=? WHERE id=?', (value, 'bad'))

    def snapshot():
        with library._transaction() as conn:
            return [tuple(row) for row in conn.execute('''SELECT id, typeof(status), hex(status),
                options, created_at, updated_at FROM batch_queue ORDER BY id''')]

    before = snapshot()
    if operation == 'write':
        with pytest.raises(ValueError, match='stored batch data was not changed'):
            batch_store.mark_batch('bad', 'working')
        with pytest.raises(ValueError, match='stored batch data was not changed'):
            batch_store.mark_batch('bad', 'error')
    else:
        expected = {**original_bad, 'status': 'error', 'journal_warning': 'Saved batch status could not be read; stored batch data was not changed.'}
        assert batch_store.get('bad') == expected
        assert {b['id']: b for b in batch_store.recent()} == {'bad': expected, 'good': original_good}
        assert batch_store.unfinished() == [original_good]
        with batch_store.archive_snapshot('bad') as (stored, _):
            assert stored == expected
    assert snapshot() == before
    assert batch_store.get('good') == original_good


def test_malformed_utf8_parent_state(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'journal.sqlite3')
    batch_store.create('batch', [], {})
    with library._transaction() as conn:
        conn.execute("UPDATE batch_queue SET status=CAST(X'FF' AS TEXT) WHERE id='batch'")
    result = batch_store.get('batch')
    assert result['status'] == 'error'
    assert result['journal_warning'] == 'Saved batch status could not be read; stored batch data was not changed.'
    assert batch_store.unfinished() == []
    with pytest.raises(ValueError):
        batch_store.mark_batch('batch', 'error')
    with library._transaction() as conn:
        assert tuple(conn.execute('SELECT typeof(status), hex(status) FROM batch_queue').fetchone()) == ('text', 'FF')


@pytest.mark.parametrize('status', ['queued', 'working', 'done', 'error'])
def test_healthy_parent_state(tmp_path, monkeypatch, status):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'journal.sqlite3')
    batch_store.create('batch', [], {})
    batch_store.mark_batch('batch', status)
    result = batch_store.get('batch')
    assert result['status'] == status
    assert 'journal_warning' not in result
    assert bool(batch_store.unfinished()) == (status in {'queued', 'working'})
    with pytest.raises(KeyError):
        batch_store.mark_batch('missing', 'error')
