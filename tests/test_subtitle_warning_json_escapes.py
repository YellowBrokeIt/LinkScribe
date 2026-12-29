"""Batch warning projection must be independent of valid JSON escape spelling."""
import json
from itertools import product
import sqlite3

import pytest

import library


ID = "a" * 32
COLLISION = "00:00:05,000 --> 00:00:06,000"
SOURCE_NOTE = "transcript.srt unavailable: " + library.SRT_TIMING_TEXT_MESSAGE
TRANSLATION_NOTE = "translation_el.srt unavailable: " + library.SRT_TIMING_TEXT_MESSAGE


@pytest.fixture
def db(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    library.save(ID, "uploaded:clip.wav", "Warning projection", "en", "local_audio_ai",
                 [{"start": 0, "end": 1, "text": "Original"}],
                 processing_metadata={"warnings": ["History"]})
    return library.DB_FILE


def write_raw(db, segments, translations):
    with sqlite3.connect(db) as connection:
        connection.execute("UPDATE transcripts SET segments=?, translations=? WHERE id=?",
                           (segments, translations, ID))


def raw_rows(db):
    with sqlite3.connect(db) as connection:
        return connection.execute("SELECT segments,translations,processing_metadata,updated_at "
                                  "FROM transcripts WHERE id=?", (ID,)).fetchone()


def segments(text):
    return [{"start": 0, "end": 1, "text": text}]


ARROWS = ["".join(parts) for parts in product(("-", r"\u002d", r"\u002D"),
                                              ("-", r"\u002d", r"\u002D"),
                                              (">", r"\u003e", r"\u003E"))]


@pytest.mark.parametrize("arrow", ARROWS)
@pytest.mark.parametrize("target", ["source", "translation", "both"])
def test_escaped_arrow_keeps_batch_warning(db, arrow, target):
    source = segments(COLLISION if target in {"source", "both"} else "Original")
    translated = {"el": segments(COLLISION if target in {"translation", "both"} else "Καλημέρα")}
    source_json = json.dumps(source, ensure_ascii=False).replace("-->", arrow)
    translation_json = json.dumps(translated, ensure_ascii=False).replace("-->", arrow)
    assert json.loads(source_json) == source
    assert json.loads(translation_json) == translated
    write_raw(db, source_json, translation_json)
    before = raw_rows(db)
    expected = ["History", *library._subtitle_text_warnings("transcript", source),
                *library._translation_subtitle_warnings(translated)]
    assert expected == ["History"] + ([SOURCE_NOTE] if target in {"source", "both"} else []) + (
        [TRANSLATION_NOTE] if target in {"translation", "both"} else [])
    assert library.get_processing_warnings([ID, "b" * 32, ID]) == {ID: expected}
    assert raw_rows(db) == before


@pytest.mark.parametrize("text", [r"A literal \u002d spelling", r"A literal \u003E spelling",
                                 "A --> B", "Greek: Καλημέρα", "A - B", "x > y"])
def test_prefilter_does_not_invent_warning(db, text):
    write_raw(db, json.dumps(segments(text)), json.dumps({"el": segments(text)}))
    before = raw_rows(db)
    assert library.get_processing_warnings([ID]) == {ID: ["History"]}
    assert raw_rows(db) == before


def test_ordinary_rows_still_do_not_decode_source(db, monkeypatch):
    write_raw(db, json.dumps(segments("Καλημέρα")), json.dumps({"el": segments("Κόσμε")}))
    def forbidden(*args):
        pytest.fail("ordinary rows must not decode source")
    monkeypatch.setattr(library, "_decode_source_segments", forbidden)
    assert library.get_processing_warnings([ID]) == {ID: ["History"]}


def test_nul_and_blob_candidates_remain_supported(db):
    source = segments("Greek\x00text")
    translation = {"el": segments(COLLISION)}
    write_raw(db, json.dumps(source), sqlite3.Binary(json.dumps(translation).encode()))
    expected = ["History", *library._subtitle_text_warnings("transcript", source), TRANSLATION_NOTE]
    assert library.get_processing_warnings([ID]) == {ID: expected}


def test_chunk_boundary_preserves_all_rows(db):
    with sqlite3.connect(db) as connection:
        row = connection.execute("SELECT source,title,language,method,segments,plain_text,translations,"
                                 "summary,highlights,processing_metadata,created_at,updated_at "
                                 "FROM transcripts WHERE id=?", (ID,)).fetchone()
        connection.executemany("INSERT INTO transcripts(id,source,title,language,method,segments,"
                               "plain_text,translations,summary,highlights,processing_metadata,created_at,"
                               "updated_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
                               [(f"{index:032x}", *row) for index in range(501)])
        last = f"{500:032x}"
        escaped = json.dumps(segments(COLLISION)).replace("-->", r"\u002D-\u003E")
        connection.execute("UPDATE transcripts SET segments=? WHERE id=?", (escaped, last))
    ids = [f"{index:032x}" for index in range(501)]
    result = library.get_processing_warnings(ids)
    assert result == {identifier: ["History"] + ([SOURCE_NOTE] if identifier == last else [])
                      for identifier in ids}
