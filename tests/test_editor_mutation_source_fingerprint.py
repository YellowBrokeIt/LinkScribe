"""An equal-revision library replacement must not receive another source's edits."""
import hashlib
import sqlite3

import pytest

import library
from source_highlights import select_highlights

ID = "a" * 32
SOURCE = "uploaded:αρχικό.wav"
REPLACEMENT = "uploaded:άλλο.wav"
SEGMENTS = [{"start": 0.0, "end": 2.0, "text": "Keep the original recording."}]


def fingerprint(source):
    return hashlib.sha256(source.encode("utf-8")).hexdigest()


@pytest.fixture(params=["UTF-8", "UTF-16le", "UTF-16be"])
def record(request, tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "saved.sqlite3")
    with sqlite3.connect(library.DB_FILE) as db:
        db.execute(f"PRAGMA encoding='{request.param}'")
    library.save(ID, SOURCE, "Original", "en", "saved", SEGMENTS)
    return library.get(ID)


def replace_source(source):
    with sqlite3.connect(library.DB_FILE) as db:
        db.execute("UPDATE transcripts SET source=? WHERE id=?", (source, ID))


def mutate(kind, revision, expected):
    kw = dict(expected_updated_at=revision, expected_source_fingerprint=expected)
    if kind == "edit":
        return library.update_revision(ID, "New title", SEGMENTS, **kw)
    if kind == "highlight":
        return library.set_highlights_revision(ID, select_highlights(SEGMENTS, source_language="en"), **kw)
    if kind == "admit":
        return library.generation_source(ID, "en", **kw)
    if kind == "generate":
        return library.add_generated_enhancement(ID, "en", SEGMENTS, **kw)
    raise AssertionError(kind)


@pytest.mark.parametrize("kind", ["edit", "highlight", "admit", "generate"])
def test_equal_revision_replacement_rejected(record, kind):
    replace_source(REPLACEMENT)
    before = library.get(ID)
    assert before["updated_at"] == record["updated_at"]
    with pytest.raises(library.EditConflict, match="source identity"):
        mutate(kind, record["updated_at"], fingerprint(SOURCE))
    assert library.get(ID) == before


@pytest.mark.parametrize("kind", ["edit", "highlight", "admit", "generate"])
def test_exact_unicode_source_allows_operation(record, kind):
    result = mutate(kind, record["updated_at"], fingerprint(SOURCE))
    assert result is not None
    saved = library.get(ID)
    assert saved["source"] == SOURCE
    if kind == "admit":
        assert saved == record
    else:
        assert saved["updated_at"] == result > record["updated_at"]
    if kind == "edit":
        assert saved["title"] == "New title"
    elif kind == "highlight":
        assert saved["highlights"] is not None
    elif kind == "generate":
        assert saved["translations"] == {"en": SEGMENTS}


def test_source_replaced_after_generation_admission(record):
    expected = fingerprint(SOURCE)
    assert mutate("admit", record["updated_at"], expected) == (SEGMENTS, "en")
    replace_source(REPLACEMENT)
    before = library.get(ID)
    with pytest.raises(library.EditConflict, match="source identity"):
        mutate("generate", record["updated_at"], expected)
    assert library.get(ID) == before


def test_legacy_revision_only_edit(record):
    assert library.update_revision(ID, "Legacy", SEGMENTS, expected_updated_at=record["updated_at"])
    assert library.get(ID)["title"] == "Legacy"
