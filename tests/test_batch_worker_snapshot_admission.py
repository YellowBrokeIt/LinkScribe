"""A pending worker must not process a stale source or configuration snapshot."""
import json
import sqlite3

import pytest
import batch_store
import library

SOURCE = 'https://vimeo.com/12345678'
OPTIONS = dict(mode='audio', language='el', model='small', speakers=False,
               target='none', summary=False, highlights=False)


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def journal(tmp_path, monkeypatch, request):
    db = tmp_path / 'journal.sqlite3'
    with sqlite3.connect(db) as conn:
        conn.execute(f"PRAGMA encoding='{request.param}'")
        conn.execute('CREATE TABLE encoding_probe(value TEXT)')
    monkeypatch.setattr(library, 'DB_FILE', db)
    for name in ('bad', 'good'):
        batch_store.create(name, [dict(id=name, source=SOURCE, title='Ελληνικά')], OPTIONS)


def snapshot():
    with library._transaction() as conn:
        return ([tuple(row) for row in conn.execute('SELECT * FROM batch_queue ORDER BY id')],
                [tuple(row) for row in conn.execute('SELECT * FROM batch_queue_items ORDER BY job_id')])


def claim(name='bad'):
    return batch_store.claim_item(name, expected_source=SOURCE, expected_options=OPTIONS)


@pytest.mark.parametrize('state', ['queued', 'working'])
@pytest.mark.parametrize('key,value', [('mode', 'captions'), ('language', 'en'),
    ('model', 'tiny'), ('speakers', True), ('speakers', 0), ('target', 'en'),
    ('summary', True), ('highlights', True), ('highlights', 0), ('model', None)])
def test_changed_settings_reject_claim(journal, state, key, value):
    if state == 'working':
        batch_store.claim_item('bad')
    changed = dict(OPTIONS)
    changed[key] = value
    with library._transaction() as conn:
        conn.execute('UPDATE batch_queue SET options=? WHERE id=?', (json.dumps(changed), 'bad'))
    before = snapshot()
    with pytest.raises(ValueError, match='Saved batch settings changed'):
        claim()
    assert snapshot() == before
    assert claim('good') is None


@pytest.mark.parametrize('state', ['queued', 'working'])
def test_changed_source_rejects_claim(journal, state):
    if state == 'working':
        batch_store.claim_item('bad')
    with library._transaction() as conn:
        conn.execute('UPDATE batch_queue_items SET source=? WHERE job_id=?', ('https://vimeo.com/87654321', 'bad'))
    before = snapshot()
    with pytest.raises(ValueError, match='Saved batch source changed'):
        claim()
    assert snapshot() == before
    assert claim('good') is None


def test_legacy_and_unused_settings_remain_compatible(journal):
    legacy = dict(OPTIONS)
    del legacy['highlights']
    legacy['unused'] = 'future metadata'
    with library._transaction() as conn:
        conn.execute('UPDATE batch_queue SET options=? WHERE id=?', (json.dumps(legacy), 'bad'))
    assert claim() is None


@pytest.mark.parametrize('status', ['done', 'error'])
def test_terminal_claim_does_not_change_journal(journal, status):
    with library._transaction() as conn:
        conn.execute("UPDATE batch_queue SET options='{}' WHERE id='bad'")
        conn.execute('UPDATE batch_queue_items SET source=?, status=? WHERE job_id=?', ('https://vimeo.com/87654321', status, 'bad'))
    before = snapshot()
    assert claim() == {'status': status, 'error': ''}
    assert snapshot() == before
