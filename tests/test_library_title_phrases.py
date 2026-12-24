"""Title search uses ordinary phrase semantics without altering stored titles."""
import json
import sqlite3

import pytest

import library


@pytest.fixture(params=['UTF-8', 'UTF-16le', 'UTF-16be'])
def db(request, tmp_path, monkeypatch):
    path = tmp_path / 'library.sqlite3'
    with sqlite3.connect(path) as connection:
        connection.execute(f"PRAGMA encoding='{request.param}'")
        connection.execute("CREATE TABLE encoding_marker (value INTEGER)")
    monkeypatch.setattr(library, 'DB_FILE', path)
    with library._transaction() as connection:
        assert connection.execute('PRAGMA encoding').fetchone()[0].lower() == request.param.lower()
    return path


def insert(identifier, title, *, body='unrelated source', translation=None, created=2):
    segments = [{'start': 0, 'end': 1, 'text': body}]
    translated = {} if translation is None else {'el': [{'start': 0, 'end': 1, 'text': translation}]}
    with library._transaction() as connection:
        connection.execute('''INSERT INTO transcripts
            (id,source,title,language,method,segments,plain_text,translations,created_at,updated_at)
            VALUES (?,?,?,?,?,?,?,?,?,?)''',
            (identifier, 'upload', title, 'en', 'test', json.dumps(segments, ensure_ascii=False),
             body, json.dumps(translated, ensure_ascii=False), created, created))


@pytest.mark.parametrize('separator', ['\t', '\r\n', '\u00a0', '\u202f', '  ', '\t \n', '\n'])
@pytest.mark.parametrize('words,query', [(('Weekly', '[update]?'), 'weekly [update]?'),
                                       (('Αθήνα', 'σήμερα!'), 'ΑΘΗΝΑ ΣΗΜΕΡΑ!')])
def test_title_phrase(db, separator, words, query):
    title = separator.join(words)
    insert('a', title)
    insert('b', words[0] + separator + 'different')
    result = library.list_items(query)
    assert [(row['id'], row['title'], row['preview']) for row in result] == [('a', title, 'unrelated source')]
    with sqlite3.connect(db) as connection:
        assert connection.execute('SELECT title FROM transcripts WHERE id=?', ('a',)).fetchone() == (title,)


def test_literal_and_accent_controls(db):
    insert('a', 'πότε\n πάλι [x]?')
    insert('b', 'ποτέ  πάλι [x]?')
    insert('c', 'πότε  πάλι xx')
    assert [row['id'] for row in library.list_items('πότε  πάλι')] == ['c']
    assert [row['id'] for row in library.list_items('πότε\n πάλι')] == ['a']
    assert [row['id'] for row in library.list_items('[x]?')] == ['b', 'a']
    assert [row['id'] for row in library.list_items('πότε')] == ['c', 'a']
    assert [row['id'] for row in library.list_items('πότε πάλι')] == ['c', 'a']
    assert not library.list_items('πότε πάλι xx?')


def test_title_source_translation_and_seek(db):
    insert('d', 'Αθήνα\tσήμερα', created=2)
    insert('c', 'source-only', body='Αθήνα\nσήμερα', created=2)
    insert('b', 'translation-only', translation='Αθήνα\u00a0σήμερα', created=1)
    insert('a', 'unrelated', created=1)
    query = 'ΑΘΗΝΑ ΣΗΜΕΡΑ'
    first = library.list_page(query, 1)
    assert [row['id'] for row in first['items']] == ['d']
    second = library.list_page(query, 1, before=(first['next_cursor']['created_at'], first['next_cursor']['id']))
    assert [row['id'] for row in second['items']] == ['c']
    third = library.list_page(query, 1, before=(second['next_cursor']['created_at'], second['next_cursor']['id']))
    assert [row['id'] for row in third['items']] == ['b']
    assert third['next_cursor'] is None
    assert [row['id'] for row in library.list_items('ΑΘΗΝΑ')] == ['d', 'c', 'b']
    assert [row['id'] for row in library.list_items()] == ['d', 'c', 'b', 'a']


def test_exact_title_and_negative_controls(db):
    insert('a', 'πότε\n πάλι [x]?')
    insert('b', 'ποτέ  πάλι [x]?')
    insert('c', 'πότε  πάλι xx')
    assert [row['id'] for row in library.list_items('πότε  πάλι')] == ['c']
    assert [row['id'] for row in library.list_items('πότε\n πάλι')] == ['a']
    assert [row['id'] for row in library.list_items('[x]?')] == ['b', 'a']
    assert [row['id'] for row in library.list_items('πότε')] == ['c', 'a']
    assert not library.list_items('πότε πάλι xx?')
    assert [row['id'] for row in library.list_items()] == ['c', 'b', 'a']
