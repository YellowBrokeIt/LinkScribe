"""New batch journals must round-trip through their strict reader."""
import sqlite3

import pytest
import batch_store
import library


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def journal(request, tmp_path, monkeypatch):
    path = tmp_path / 'journal.sqlite3'
    with sqlite3.connect(path) as conn:
        conn.execute(f"PRAGMA encoding='{request.param}'")
        conn.execute('CREATE TABLE transcripts(id TEXT PRIMARY KEY, title TEXT NOT NULL)')
    def connect():
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        return conn
    monkeypatch.setattr(library, '_connect', connect)
    batch_store.create('existing', [{'id': 'old', 'source': 'source', 'title': 'Existing'}], {})
    return connect


def snapshot(connect):
    conn = connect()
    try:
        return ([tuple(row) for row in conn.execute('SELECT * FROM batch_queue ORDER BY id')],
                [tuple(row) for row in conn.execute('SELECT * FROM batch_queue_items ORDER BY job_id')])
    finally:
        conn.close()


def items():
    return [{'id': 'new1', 'source': 'source1', 'title': 'English'},
            {'id': 'new2', 'source': 'source2', 'title': 'Ελληνικά 🙂'}]


@pytest.mark.parametrize('options', [[], {'number': float('nan')}, {'nested': [float('inf')]},
    {'text': '\ud800'}, {'\ud800': 'value'}, {1: 'coerced'}, {1: 'duplicate', '1': 'other'},
    {'tuple': ('a', 'b')}, {'unsupported': object()}])
def test_invalid_options_leave_existing_journal_unchanged(journal, options):
    before = snapshot(journal)
    with pytest.raises(ValueError, match=batch_store.UNREADABLE_OPTIONS):
        batch_store.create('new', items(), options)
    assert snapshot(journal) == before


@pytest.mark.parametrize('field', ['id', 'source', 'title'])
@pytest.mark.parametrize('value', [b'bytes', 12, None, '\ud800'])
def test_invalid_second_item_leaves_no_partial_batch(journal, field, value):
    before = snapshot(journal)
    children = items()
    children[1][field] = value
    with pytest.raises(ValueError, match=batch_store.UNREADABLE_ITEM_METADATA):
        batch_store.create('new', children, {})
    assert snapshot(journal) == before


def test_valid_nested_options_and_unicode_are_preserved(journal):
    options = {'mode': 'smart', 'speakers': False, 'highlights': True,
               'extra': {'Ελληνικά': ['🙂', 2, 0.5, None]}}
    batch_store.create('new', items(), options)
    conn = journal()
    try:
        row = conn.execute('SELECT options FROM batch_queue WHERE id=?', ('new',)).fetchone()
        assert library._decode_optional_json(row['options']) == options
        assert [tuple(row) for row in conn.execute('SELECT job_id,source,title FROM batch_queue_items '
            'WHERE batch_id=? ORDER BY position', ('new',))] == [tuple(child.values()) for child in items()]
    finally:
        conn.close()
