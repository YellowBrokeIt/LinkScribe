"""Optional damaged highlights must not make an otherwise readable transcript inaccessible."""
import json
import sqlite3

import pytest

import library
from source_highlights import NOTICE, _excerpt, _source_details

SEGMENTS = [{"start": 0, "end": 2, "text": "Απόφαση: περιμένουμε.", "speaker": "Speaker 1"}]
WARN = "Αρχική προειδοποίηση"
RECOVERY = "Saved source highlights were damaged or no longer matched the transcript. Create them again; the original transcript is retained."


def valid_highlights():
    return {"kind": "source_highlights", "version": 1,
            "method": "deterministic_source_selection",
            "source_sha256": _source_details(SEGMENTS)[0], "source_segment_count": 1,
            "selected_segment_count": 1, "excerpts": [_excerpt(SEGMENTS, 0, 0)],
            "warnings": [NOTICE]}


def put(highlights):
    with library._transaction() as conn:
        conn.execute("""INSERT INTO transcripts
            (id,source,title,language,method,segments,plain_text,translations,summary,
             highlights,processing_metadata,created_at,updated_at)
            VALUES ('a','source','τίτλος','el','local_audio_ai',?,?,?,?,?,?,1,1)""",
            (json.dumps(SEGMENTS, ensure_ascii=False), SEGMENTS[0]["text"],
             json.dumps({"en": [{**SEGMENTS[0], "text": "Decision: we will wait."}]}), json.dumps({"summary": "saved", "key_points": [], "chapters": []}), highlights,
             json.dumps({"warnings": [WARN]}, ensure_ascii=False)))


def raw_snapshot():
    with library._transaction() as conn:
        return tuple(conn.execute("SELECT hex(highlights),typeof(highlights),hex(segments),"
                                  "hex(processing_metadata),updated_at FROM transcripts").fetchone())


@pytest.mark.parametrize("bad", ['{', '[' * 10000 + ']' * 10000, sqlite3.Binary(b'\xff'),
                                4.5, '[]', '{"x":"\\ud800"}'],
                         ids=['syntax', 'depth', 'blob', 'numeric', 'shape', 'surrogate'])
def test_invalid_highlights_preserve_source(tmp_path, monkeypatch, bad):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    put(bad)
    before = raw_snapshot()
    record = library.get('a')
    assert record['segments'] == SEGMENTS
    assert record['translations'] == {"en": [{**SEGMENTS[0], "text": "Decision: we will wait."}]}
    assert record['summary'] == {"summary": "saved", "key_points": [], "chapters": []}
    assert record['highlights'] is None
    assert record['processing_metadata']['warnings'] == [WARN, RECOVERY]
    json.dumps(record, ensure_ascii=False).encode('utf-8')
    assert raw_snapshot() == before


def test_invalid_utf8_text_is_isolated(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    put(None)
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET highlights=CAST(X'FF' AS TEXT)")
    before = raw_snapshot()
    record = library.get('a')
    assert record['segments'] == SEGMENTS
    assert record['highlights'] is None
    assert record['processing_metadata']['warnings'] == [WARN, RECOVERY]
    assert raw_snapshot() == before


@pytest.mark.parametrize('storage', ['text', 'utf16-blob', 'utf16le-database', 'utf16be-database', 'absent'])
def test_valid_highlights_remain_unchanged(tmp_path, monkeypatch, storage):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    if storage.endswith('-database'):
        encoding = 'UTF-16le' if storage.startswith('utf16le') else 'UTF-16be'
        with sqlite3.connect(library.DB_FILE) as conn:
            conn.execute(f"PRAGMA encoding='{encoding}'")
            conn.execute('CREATE TABLE encoding_probe (value TEXT)')
    expected = None if storage == 'absent' else valid_highlights()
    raw = json.dumps(expected, ensure_ascii=False) if expected is not None else None
    if storage == 'utf16-blob':
        raw = sqlite3.Binary(raw.encode('utf-16'))
    put(raw)
    before = raw_snapshot()
    record = library.get('a')
    assert record['highlights'] == expected
    assert record['segments'] == SEGMENTS
    assert record['processing_metadata']['warnings'] == [WARN]
    assert raw_snapshot() == before
    assert library.get('missing') is None


def test_core_damage_is_not_hidden(tmp_path, monkeypatch):
    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    put(None)
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET segments=CAST(X'FF' AS TEXT)")
    with pytest.raises(library.UnreadableTranscript) as exc:
        library.get('a')
    assert isinstance(exc.value.__cause__, sqlite3.OperationalError)
