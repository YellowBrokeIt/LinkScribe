"""Damaged batch ordering metadata must not hide intact saved records."""
import json
import sqlite3

import pytest

import batch_store
import library

NOTICE = 'Saved batch item order could not be read; stored item data was not changed.'


@pytest.mark.parametrize('encoding, invalid_hex', [('UTF-8', 'FF'), ('UTF-16le', '00D8'), ('UTF-16be', 'D800')])
@pytest.mark.parametrize('damage', ['text', 'blob', 'negative', 'fractional', 'nonnumeric'])
def test_invalid_position_preserves_history_and_rejects_writes(tmp_path, monkeypatch, encoding, invalid_hex, damage):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute('CREATE TABLE encoding_probe(value TEXT)')
    children = [dict(id=i, source=f'https://vimeo.com/1234567{n}', title='Ελληνικά')
                for n, i in enumerate(('first', 'second', 'third'))]
    batch_store.create('batch', children, {})
    batch_store.create('peer', [dict(id='other', source='https://vimeo.com/12345678', title='Peer')], {})
    library.save('first', children[0]['source'], children[0]['title'], 'el', 'local_audio_ai',
                 [{'start': 0, 'end': 1, 'text': 'Καλημέρα'}])
    batch_store.mark_item('first', 'done', library_id='first')
    healthy = batch_store.get('peer')
    with library._transaction() as conn:
        if damage == 'text':
            conn.execute(f"UPDATE batch_queue_items SET position=CAST(X'{invalid_hex}' AS TEXT) WHERE job_id='first'")
        else:
            value = {'blob': b'\xff', 'negative': -1, 'fractional': 0.5, 'nonnumeric': 'bad'}[damage]
            conn.execute("UPDATE batch_queue_items SET position=? WHERE job_id='first'", (value,))
    def snapshot():
        with library._transaction() as conn:
            return [tuple(row) for row in conn.execute('SELECT job_id,typeof(position),hex(position),status,error,library_id,updated_at FROM batch_queue_items ORDER BY job_id')]
    before = snapshot()
    projected = batch_store.get('batch')
    assert [row['id'] for row in projected['jobs']] == ['second', 'third', 'first']
    assert [row['position'] for row in projected['jobs']] == [1, 2, None]
    damaged = projected['jobs'][-1]
    assert damaged['journal_warning'] == NOTICE
    assert damaged['status'] == 'done' and damaged['library_id'] == 'first'
    assert all('journal_warning' not in row for row in projected['jobs'][:2])
    assert batch_store.get('peer') == healthy
    for read in (batch_store.recent, batch_store.unfinished):
        rows = {b['id']: b for b in read()}
        assert rows == {'batch': projected, 'peer': healthy}
        json.dumps(rows, ensure_ascii=False, allow_nan=False).encode('utf-8')
    with batch_store.archive_snapshot('batch') as (stored, get_record):
        assert stored == projected
        assert get_record('first')['segments'][0]['text'] == 'Καλημέρα'
    with pytest.raises(ValueError, match=NOTICE):
        batch_store.claim_item('first')
    with pytest.raises(ValueError, match=NOTICE):
        batch_store.mark_item('first', 'error', error='Must not overwrite')
    assert snapshot() == before
