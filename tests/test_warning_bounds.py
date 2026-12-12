"""Bound saved batch warnings without rewriting damaged provenance."""
import json
import sqlite3

import pytest

import library

NOTICE = "Saved processing warnings could not be fully read; the library record was not changed."
KEEP = "Διατηρείται η προειδοποίηση"


def insert(conn, identifier, metadata):
    conn.execute("""INSERT INTO transcripts
        (id,source,title,language,method,segments,plain_text,processing_metadata,created_at,updated_at)
        VALUES (?, 'source', 'title', 'el', 'local_audio_ai', '[]', '', ?, 1, 1)""",
        (identifier, metadata))


def snapshot():
    with library._transaction() as conn:
        return [tuple(row) for row in conn.execute(
            "SELECT id,hex(processing_metadata),typeof(processing_metadata),updated_at "
            "FROM transcripts ORDER BY id")]


@pytest.mark.parametrize('bad,expected', [
    ({'warnings': [KEEP, 'x' * 4097]}, [KEEP, NOTICE]),
    ({'warnings': [KEEP, 'α' * 4097]}, [KEEP, NOTICE]),
    ({'warnings': [str(i) for i in range(101)]}, [NOTICE]),
    ({'warnings': [str(i) + 'α' * 4090 for i in range(5)]}, [NOTICE]),
    ({'warnings': [KEEP], 'model': {'api_key': 'prohibited'}}, [KEEP, NOTICE]),
    ({'warnings': [KEEP], 'duration': float('nan')}, [KEEP, NOTICE]),
    ({'warnings': [KEEP], 'model': {'a': {'b': {'c': {'d': {'e': {'f': {'g': {'h': {'i': 1}}}}}}}}}}, [KEEP, NOTICE]),
], ids=['long-ascii', 'long-greek', 'too-many', 'utf8-byte-budget', 'prohibited', 'nonfinite', 'depth'])
def test_invalid_bounds_are_explicit_and_isolated(tmp_path, monkeypatch, bad, expected):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    with library._transaction() as conn:
        insert(conn, 'a', json.dumps(bad, ensure_ascii=False))
        insert(conn, 'b', json.dumps({'warnings': [KEEP]}, ensure_ascii=False))
    before = snapshot()
    assert library.get_processing_warnings(['a', 'b']) == {'a': expected, 'b': [KEEP]}
    assert snapshot() == before


@pytest.mark.parametrize('encoding', ['UTF-8', 'UTF-16le', 'UTF-16be'])
def test_valid_boundary_and_legacy_filtering(tmp_path, monkeypatch, encoding):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute('CREATE TABLE encoding_probe (value TEXT)')
    exact = 'α' * 4096
    with library._transaction() as conn:
        insert(conn, 'a', json.dumps({'warnings': [exact, KEEP, KEEP, ' ', 1]}, ensure_ascii=False))
        insert(conn, 'b', '')
        insert(conn, 'c', '{}')
    before = snapshot()
    # Empty stored text is unreadable provenance, not an empty JSON object.
    assert library.get_processing_warnings(['a', 'b', 'c']) == {
        'a': [exact, KEEP], 'b': [NOTICE], 'c': []}
    assert snapshot() == before
