"""Pending claims must not use a stale snapshot of unreadable batch settings."""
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
        batch_store.create(name, [dict(id=name, source='https://vimeo.com/12345678', title='Ελληνικά')], {'mode': 'audio', 'language': 'el'})
    return db


def snapshot():
    with library._transaction() as conn:
        return ([tuple(row) for row in conn.execute('SELECT id, typeof(options), hex(options), status, updated_at FROM batch_queue ORDER BY id')],
                [tuple(row) for row in conn.execute('SELECT * FROM batch_queue_items ORDER BY job_id')])


@pytest.mark.parametrize('encoding', ['UTF-8', 'UTF-16le', 'UTF-16be'])
@pytest.mark.parametrize('damage', ['{', '[]', 'null', 'duplicate', 'nested', 'blob', 'deep'])
@pytest.mark.parametrize('state', ['queued', 'working'])
def test_pending_claim_rejects_late_options_damage(journal, encoding, damage, state):
    if state == 'working':
        assert batch_store.claim_item('bad') is None
    assert batch_store.get('bad')['options']['language'] == 'el'
    with library._transaction() as conn:
        value = {'duplicate': '{"mode":"audio","mode":"captions"}',
                 'nested': '{"extra":{"x":1,"x":2}}',
                 'blob': '{"mode":"audio"}'.encode(encoding),
                 'deep': '[' * 2000 + '0' + ']' * 2000}.get(damage, damage)
        conn.execute('UPDATE batch_queue SET options=? WHERE id=?', (value, 'bad'))
    assert batch_store.get('bad')['options'] is None
    before = snapshot()
    with pytest.raises(ValueError, match='Saved batch settings could not be read'):
        batch_store.claim_item('bad')
    assert snapshot() == before
    assert batch_store.claim_item('good') is None


@pytest.mark.parametrize('encoding', ['UTF-8'])
def test_invalid_utf8_options_reject_claim(journal, encoding):
    with library._transaction() as conn:
        conn.execute("UPDATE batch_queue SET options=CAST(X'FF' AS TEXT) WHERE id='bad'")
    before = snapshot()
    with pytest.raises(ValueError, match='Saved batch settings could not be read'):
        batch_store.claim_item('bad')
    assert snapshot() == before


@pytest.mark.parametrize('encoding', ['UTF-8', 'UTF-16le', 'UTF-16be'])
def test_existing_terminal_or_inflight_acknowledgement_survives_options_damage(journal, encoding):
    assert batch_store.claim_item('bad') is None
    with library._transaction() as conn:
        conn.execute("UPDATE batch_queue SET options='{' WHERE id='bad'")
    # An already-running attempt may acknowledge its result. Do not lose it
    # merely because settings became unreadable after the claim.
    assert batch_store.mark_item('bad', 'error', error='Existing attempt failed') == 'error'
    before = snapshot()
    assert batch_store.claim_item('bad') == {'status': 'error', 'error': 'Existing attempt failed'}
    assert snapshot() == before
    assert batch_store.claim_item('good') is None
