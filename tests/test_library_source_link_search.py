"""Locate saved recordings by a supported public video link, without fetching it."""
import os
from pathlib import Path
import shutil
import sqlite3
import zipfile

import pytest

import library


SEGMENTS = [{"start": 0, "end": 2, "text": "Αρχικό κείμενο / original spoken text."}]


def ids(query, **kwargs):
    return [row["id"] for row in library.list_page(query, **kwargs)["items"]]


def snapshot():
    with library._transaction() as db:
        return [tuple(row) for row in db.execute(
            "SELECT id,hex(source),hex(title),hex(segments),hex(translations),created_at,updated_at "
            "FROM transcripts ORDER BY id")]


@pytest.fixture(params=["UTF-8", "UTF-16le", "UTF-16be"])
def records(tmp_path, monkeypatch, request):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    with sqlite3.connect(library.DB_FILE) as db:
        db.execute(f"PRAGMA encoding='{request.param}'")
        db.execute("CREATE TABLE encoding_probe (value TEXT)")
        assert db.execute("PRAGMA encoding").fetchone()[0] == request.param
    rows = {
        "a": "https://www.dailymotion.com/video/xbvubxi",
        "b": "https://dai.ly/xbvubxi",
        "c": "https://www.dailymotion.com/video/xBvubxi",
        "d": "https://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "e": "https://vimeo.com/19934655",
        "f": "https://player.vimeo.com/video/19934655",
        "1": "uploaded:clip.wav",
        "2": "https://dai.ly/video/xbvubxi",
        "3": "https://www.dailymotion.com.evil.example/video/xbvubxi",
        "4": "https://www.youtube.com/watch?v=dQw4w9WgXcQ&v=abcdefghijk",
        "5": "https://www.dailymotion.com/video/xbvubxi",
        "6": "https://www.dailymotion.com/video/xbvubxi",
    }
    for key, source in rows.items():
        library.save(key * 32, source, "Title " + key, "el", "asr", SEGMENTS)
    with library._transaction() as db:
        db.execute("UPDATE transcripts SET created_at=100")
        # BLOB or unreadable mandatory metadata must not become searchable.
        db.execute("UPDATE transcripts SET source=CAST(source AS BLOB) WHERE id=?", ("5" * 32,))
        invalid = {"UTF-8": "FF", "UTF-16le": "00D8", "UTF-16be": "D800"}[request.param]
        db.execute(f"UPDATE transcripts SET source=CAST(X'{invalid}' AS TEXT) WHERE id=?", ("6" * 32,))
    return rows


@pytest.mark.parametrize("query,expected", [
    ("https://www.dailymotion.com/video/xbvubxi", "ba"),
    ("dai.ly/xbvubxi?start=20", "ba"),
    ("https://www.dailymotion.com/video/xbvubxi_tears-of-steel", "ba"),
    ("https://www.dailymotion.com/video/xBvubxi", "c"),
    ("https://youtu.be/dQw4w9WgXcQ?si=example", "d"),
    ("https://youtube.com/watch?v=dqw4w9wgxcq", ""),
    ("https://vimeo.com/19934655", "fe"),
    ("https://player.vimeo.com/video/19934655?autoplay=1", "fe"),
    ("https://dai.ly/video/xbvubxi", ""),
    ("https://www.dailymotion.com.evil.example/video/xbvubxi", ""),
    ("https://youtube.com/watch?v=dQw4w9WgXcQ&v=abcdefghijk", ""),
])
def test_source_link_identity(records, query, expected):
    before = snapshot()
    assert ids(query) == [key * 32 for key in expected]
    assert snapshot() == before


def test_seek_pagination_and_existing_literal_search(records):
    before = snapshot()
    first = library.list_page("dai.ly/xbvubxi", limit=1)
    cursor = first["next_cursor"]
    assert [row["id"] for row in first["items"]] == ["b" * 32]
    assert cursor == {"created_at": 100, "id": "b" * 32}
    assert ids("dai.ly/xbvubxi", limit=1, before=(cursor["created_at"], cursor["id"])) == ["a" * 32]
    assert ids("Title c") == ["c" * 32]
    assert len(ids("ΑΡΧΙΚΟ ΚΕΙΜΕΝΟ")) == len(records)
    assert snapshot() == before


def test_url_mentioned_in_text_remains_searchable(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    query = "https://dai.ly/xbvubxi"
    library.save("a" * 32, "uploaded:clip.wav", "A recording", "en", "asr",
                 [{"start": 0, "end": 2, "text": "The address is " + query}])
    assert ids(query) == ["a" * 32]


def test_retained_actual_recordings(tmp_path, monkeypatch):
    artifact = os.environ.get("LINKSCRIBE_LIVE_SEARCH_ARTIFACT")
    if not artifact:
        pytest.skip("Retained live source artifact not supplied")
    with zipfile.ZipFile(artifact) as archive, archive.open("library.sqlite3") as source:
        dbfile = tmp_path / "library.sqlite3"
        with dbfile.open("wb") as target:
            shutil.copyfileobj(source, target)
    monkeypatch.setattr(library, "DB_FILE", dbfile)
    before = snapshot()
    expected = {"d5b8cd8defcb4a04bf84826200aca28b", "5709ddce23dd421b86eb6aa2fc9eeca4"}
    for query in ("https://www.dailymotion.com/video/xbvubxi", "https://dai.ly/xbvubxi",
                  "https://www.dailymotion.com/video/xbvubxi_tears-of-steel"):
        assert set(ids(query)) == expected
    assert snapshot() == before
