"""Damaged batch source storage must not abort history or expose a usable URL."""
import sqlite3

import pytest
import batch_store
import library


@pytest.mark.parametrize('encoding,storage', [
    ('UTF-8', 'invalid-text'), ('UTF-8', 'invalid-blob'),
    ('UTF-16le', 'invalid-blob'), ('UTF-16be', 'invalid-blob'),
    ('UTF-8', 'valid-blob'), ('UTF-16le', 'valid-blob'),
    ('UTF-16be', 'valid-blob'), ('UTF-8', 'healthy'),
    ('UTF-16le', 'healthy'), ('UTF-16be', 'healthy'),
])
def test_source_storage_isolation(tmp_path, monkeypatch, encoding, storage):
    db = tmp_path / 'journal.sqlite3'
    with sqlite3.connect(db) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute('CREATE TABLE encoding_probe(value TEXT)')
    monkeypatch.setattr(library, 'DB_FILE', db)
    options = {'mode': 'audio', 'language': 'el'}
    items = [dict(id=str(n), source=f'https://vimeo.com/{12345670+n}', title='Ελληνικά 🙂')
             for n in range(3)]
    batch_store.create('bad', items[:2], options)
    batch_store.create('good', items[2:], options)
    original_bad, original_good = batch_store.get('bad'), batch_store.get('good')
    if storage != 'healthy':
        expression = 'CAST(? AS TEXT)' if storage == 'invalid-text' else '?'
        value = items[0]['source'].encode(encoding) if storage == 'valid-blob' else b'\xff'
        with library._transaction() as conn:
            conn.execute(f'UPDATE batch_queue_items SET source={expression} WHERE job_id=?', (value, '0'))

    def snapshot():
        with library._transaction() as conn:
            return [tuple(row) for row in conn.execute('''SELECT job_id, typeof(source), hex(source), title,
                status, error, library_id, updated_at FROM batch_queue_items ORDER BY job_id''')]

    before = snapshot()
    expected = original_bad
    if storage != 'healthy':
        expected = {**original_bad, 'jobs': [
            {**original_bad['jobs'][0], 'source': '(Unreadable saved source)',
             'journal_warning': batch_store.UNREADABLE_ITEM_METADATA}, original_bad['jobs'][1]]}
    assert batch_store.get('bad') == expected
    assert batch_store.get('good') == original_good
    for read in (batch_store.recent, batch_store.unfinished):
        assert {b['id']: b for b in read()} == {'bad': expected, 'good': original_good}
    with batch_store.archive_snapshot('bad') as (stored, _):
        assert stored == expected
    assert snapshot() == before
