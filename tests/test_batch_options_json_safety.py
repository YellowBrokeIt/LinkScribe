"""Durable batch options must use the same strict JSON admission as saved enhancements."""
import json
import sqlite3

import pytest

import batch_store


@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be"])
@pytest.mark.parametrize("extra", [
    'NaN', 'Infinity', '-Infinity', '1e999', '-1e999',
    r'"\ud800"', r'{"\udfff": 1}', r'["\ud800"]',
])
def test_unsafe_options_are_unreadable(encoding, extra):
    # Use SQLite's actual storage encoding, as the journal read and claim do.
    with sqlite3.connect(":memory:") as conn:
        conn.execute(f"PRAGMA encoding='{encoding}'")
        conn.execute("CREATE TABLE batch_queue(options TEXT)")
        conn.execute("INSERT INTO batch_queue VALUES (?)", ('{"mode":"audio","extra":' + extra + '}',))
        raw, storage = conn.execute("SELECT CAST(options AS BLOB), typeof(options) FROM batch_queue").fetchone()
        assert batch_store._decode_options(raw, storage, encoding) is None


@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be"])
def test_valid_extended_options_are_preserved(encoding):
    options = {"mode": "audio", "language": "el", "highlights": True,
               "extra": {"title": "Καλημέρα 😀", "values": [1.5, None, False]}}
    raw = json.dumps(options, ensure_ascii=False).encode(encoding)
    assert batch_store._decode_options(raw, "text", encoding) == options
    assert batch_store._decode_options(raw, "blob", encoding) is None
    assert batch_store._decode_options(b"{}", "integer", encoding) is None
