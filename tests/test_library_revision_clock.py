"""Saved revision tokens must never be reused by clock adjustments."""
import math
import sys

import pytest

import library
from source_highlights import select_highlights

ID = "c" * 32
SEGMENTS = [{"start": 0.0, "end": 2.0, "text": "Καλημέρα από την Αθήνα."}]


@pytest.fixture
def clock(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    now = [100.0]
    monkeypatch.setattr(library.time, "time", lambda: now[0])
    library.save(ID, "uploaded:clip.wav", "Original", "el", "local_audio_ai", SEGMENTS)
    return now


def test_clock_rollback_cannot_reuse_old_edit_revision(clock):
    original = library.get(ID)["updated_at"]
    clock[0] = 200.0
    first = library.update_revision(ID, "First", SEGMENTS, expected_updated_at=original)
    clock[0] = original
    second = library.update_revision(ID, "Second", SEGMENTS, expected_updated_at=first)
    assert second > first > original
    with pytest.raises(library.EditConflict):
        library.update_revision(ID, "Stale", SEGMENTS, expected_updated_at=original)
    assert library.get(ID)["title"] == "Second"


@pytest.mark.parametrize("time_after", [100.0, 50.0])
def test_highlights_advance_revision_even_with_unchanged_or_reversed_clock(clock, time_after):
    original = library.get(ID)["updated_at"]
    clock[0] = time_after
    highlights = select_highlights(SEGMENTS, source_language="el")
    assert library.set_highlights(ID, highlights)
    saved = library.get(ID)
    assert saved["updated_at"] == math.nextafter(original, math.inf)
    assert saved["highlights"] == highlights
    with pytest.raises(library.EditConflict):
        library.update_revision(ID, "Stale", SEGMENTS, expected_updated_at=original)
    assert library.get(ID) == saved


def test_exhausted_revision_fails_closed(clock):
    clock[0] = sys.float_info.max
    revision = library.update_revision(ID, "Extreme", SEGMENTS)
    assert revision == sys.float_info.max
    before = library.get(ID)
    with pytest.raises(library.EditConflict):
        library.update_revision(ID, "Invalid", SEGMENTS, expected_updated_at=revision)
    with pytest.raises(library.EditConflict):
        library.set_highlights(ID, select_highlights(SEGMENTS, source_language="el"))
    assert library.get(ID) == before
