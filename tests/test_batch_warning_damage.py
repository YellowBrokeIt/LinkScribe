"""One damaged warning field must not hide an entire saved batch history."""
import json
import sqlite3

import pytest

import library


NOTICE = "Saved processing warnings could not be fully read; the library record was not changed."
HEALTHY = 'Αρχική προειδοποίηση'


def put(conn, identifier, metadata):
    conn.execute("""INSERT INTO transcripts
        (id,source,title,language,method,segments,plain_text,processing_metadata,created_at,updated_at)
        VALUES (?, 'source', 'title', 'el', 'local_audio_ai', '[]', '', ?, 1, 1)""",
        (identifier, metadata))


def raw_rows():
    with library._transaction() as conn:
        return conn.execute("SELECT id,hex(processing_metadata),typeof(processing_metadata) "
                            "FROM transcripts ORDER BY id").fetchall()


@pytest.mark.parametrize('bad', ['{', '[' * 2000 + ']' * 2000,
    sqlite3.Binary(b'\xff'), '{"warnings":["\\ud800"]}',
    '{"warnings":["keep", "\\ud800", "keep"]}', '[]', '{"warnings":1}'],
    ids=['syntax', 'depth', 'blob', 'surrogate', 'mixed', 'not-object', 'not-list'])
def test_damaged_warning_is_explicit_and_healthy_rows_survive(tmp_path, monkeypatch, bad):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    with library._transaction() as conn:
        put(conn, 'a', bad)
        put(conn, 'b', json.dumps({'warnings': [HEALTHY, HEALTHY, ' ', 1]}, ensure_ascii=False))
    before = [tuple(row) for row in raw_rows()]
    result = library.get_processing_warnings(['a', 'b', 'a', '', 'missing'])
    expected = ['keep', NOTICE] if isinstance(bad, str) and 'keep' in bad else [NOTICE]
    assert result == {'a': expected, 'b': [HEALTHY]}
    json.dumps(result, ensure_ascii=False).encode('utf-8')
    assert [tuple(row) for row in raw_rows()] == before


def test_invalid_utf8_sqlite_text_does_not_break_other_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    with library._transaction() as conn:
        put(conn, 'a', '{}')
        put(conn, 'b', json.dumps({'warnings': [HEALTHY]}, ensure_ascii=False))
        conn.execute("UPDATE transcripts SET processing_metadata=CAST(X'FF' AS TEXT) WHERE id='a'")
    before = [tuple(row) for row in raw_rows()]
    assert library.get_processing_warnings(['a', 'b']) == {'a': [NOTICE], 'b': [HEALTHY]}
    assert [tuple(row) for row in raw_rows()] == before


def test_multiple_query_chunks_keep_valid_and_damaged_warnings(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    identifiers = [f'{i:032x}' for i in range(502)]
    with library._transaction() as conn:
        for identifier in identifiers:
            put(conn, identifier, '{}')
        conn.execute('UPDATE transcripts SET processing_metadata=? WHERE id=?', ('{', identifiers[499]))
        conn.execute('UPDATE transcripts SET processing_metadata=? WHERE id=?',
                     (json.dumps({'warnings': [HEALTHY]}), identifiers[501]))
    result = library.get_processing_warnings(identifiers)
    assert len(result) == len(identifiers)
    assert result[identifiers[499]] == [NOTICE]
    assert result[identifiers[500]] == []
    assert result[identifiers[501]] == [HEALTHY]


def test_unexpected_sql_failure_still_propagates(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    connection = sqlite3.connect(':memory:')
    connection.row_factory = sqlite3.Row
    monkeypatch.setattr(library, '_connect', lambda: connection)
    with pytest.raises(sqlite3.OperationalError, match='no such table'):
        library.get_processing_warnings(['a'])
    with pytest.raises(sqlite3.ProgrammingError, match='closed'):
        connection.execute('SELECT 1')


@pytest.mark.parametrize('storage', ['text', 'utf16-blob', 'utf16-database'])
def test_valid_unicode_warning_storage_remains_compatible(tmp_path, monkeypatch, storage):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    if storage == 'utf16-database':
        conn = sqlite3.connect(library.DB_FILE)
        conn.execute("PRAGMA encoding='UTF-16'")
        conn.execute("CREATE TABLE encoding_probe (value TEXT)")
        conn.close()
    metadata = json.dumps({'warnings': [HEALTHY]}, ensure_ascii=False)
    if storage == 'utf16-blob':
        metadata = sqlite3.Binary(metadata.encode('utf-16'))
    with library._transaction() as conn:
        put(conn, 'a', metadata)
    assert library.get_processing_warnings(['a']) == {'a': [HEALTHY]}
