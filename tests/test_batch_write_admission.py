"""A stale batch snapshot cannot authorize writes to damaged journal rows."""
import sqlite3

import pytest
import batch_store
import library


@pytest.fixture
def journal(tmp_path, monkeypatch, encoding):
    db = tmp_path / 'journal.sqlite3'
    with sqlite3.connect(db) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute('CREATE TABLE encoding_probe(value TEXT)')
    monkeypatch.setattr(library, 'DB_FILE', db)
    for name in ('bad', 'good'):
        batch_store.create(name, [dict(id=name, source='https://vimeo.com/12345678', title='Ελληνικά 🙂')], {})
    return db


def snapshot():
    with library._transaction() as conn:
        return ([tuple(row) for row in conn.execute('SELECT id, typeof(status), hex(status), updated_at FROM batch_queue ORDER BY id')],
                [tuple(row) for row in conn.execute('''SELECT job_id, typeof(status), hex(status),
                    typeof(source), hex(source), typeof(title), hex(title), typeof(error), hex(error),
                    library_id, updated_at FROM batch_queue_items ORDER BY job_id''')])


@pytest.mark.parametrize('encoding', ['UTF-8', 'UTF-16le', 'UTF-16be'])
@pytest.mark.parametrize('field', ['parent', 'status', 'source', 'title', 'error'])
@pytest.mark.parametrize('operation', ['claim', 'acknowledge'])
def test_damaged_journal_write_is_rejected(journal, encoding, field, operation):
    with library._transaction() as conn:
        if field == 'parent':
            conn.execute('UPDATE batch_queue SET status=? WHERE id=?', ('queued'.encode(encoding), 'bad'))
        else:
            value = {'status': 'queued', 'source': 'https://vimeo.com/12345678', 'title': 'Ελληνικά 🙂', 'error': ''}[field]
            conn.execute(f'UPDATE batch_queue_items SET {field}=? WHERE job_id=?', (value.encode(encoding), 'bad'))
    before = snapshot()
    notice = batch_store.UNREADABLE_BATCH_STATUS if field == 'parent' else batch_store.UNREADABLE_ITEM_METADATA
    with pytest.raises(ValueError, match=notice):
        if operation == 'claim':
            batch_store.claim_item('bad')
        else:
            batch_store.mark_item('bad', 'error', title='Replacement', error='Replacement error')
    assert snapshot() == before
    assert batch_store.claim_item('good') is None
    assert batch_store.mark_item('good', 'error', error='Healthy failure') == 'error'
    assert batch_store.claim_item('good') == {'status': 'error', 'error': 'Healthy failure'}


@pytest.mark.parametrize('encoding', ['UTF-8'])
@pytest.mark.parametrize('field', ['status', 'source', 'title', 'error'])
def test_invalid_utf8_rejected_before_claim_or_acknowledgement(journal, encoding, field):
    with library._transaction() as conn:
        conn.execute(f"UPDATE batch_queue_items SET {field}=CAST(X'FF' AS TEXT) WHERE job_id='bad'")
    before = snapshot()
    for action in (lambda: batch_store.claim_item('bad'), lambda: batch_store.mark_item('bad', 'working')):
        with pytest.raises(ValueError, match=batch_store.UNREADABLE_ITEM_METADATA):
            action()
        assert snapshot() == before


@pytest.mark.parametrize('encoding', ['UTF-8', 'UTF-16le', 'UTF-16be'])
def test_healthy_terminal_and_removed_state_unchanged(journal, encoding):
    assert batch_store.claim_item('good') is None
    assert batch_store.mark_item('good', 'done', library_id='missing') == 'error'
    assert batch_store.claim_item('good') == {'status': 'error', 'error': batch_store.REMOVED_ERROR}
    assert batch_store.mark_item('good', 'error', error='late failure') == 'error'
    assert batch_store.claim_item('good') == {'status': 'error', 'error': batch_store.REMOVED_ERROR}
    with pytest.raises(KeyError):
        batch_store.claim_item('absent')
    with pytest.raises(KeyError):
        batch_store.mark_item('absent', 'error')
