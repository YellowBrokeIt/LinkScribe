"""Current subtitle availability must follow admitted text, not stale stored notices."""
import sqlite3

import pytest

import library


ID = "a" * 32
OTHER = "Recognition was retried once."


def seg(text):
    return [{"start": 0, "end": 1, "text": text}]


def note(prefix, reason):
    if reason == "nul":
        return f"{prefix}.srt / {prefix}.vtt unavailable: {library.SUBTITLE_NUL_MESSAGE}"
    return f"{prefix}.srt unavailable: {getattr(library, 'SRT_' + reason.upper() + '_TEXT_MESSAGE')}"


@pytest.mark.parametrize("prefix", ["transcript", "translation_en", "translation_el"])
@pytest.mark.parametrize("stored,current", [
    ("nul", "safe"), ("markup", "safe"), ("ass", "safe"), ("timing", "safe"),
    ("nul", "markup"), ("markup", "nul"), ("markup", "markup"),
])
def test_read_views_reconcile_subtitle_notes(tmp_path, monkeypatch, prefix, stored, current):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    text = {"safe": "Καλημέρα κόσμε", "markup": "Literal <b>text</b>", "nul": "A\0B"}[current]
    source = seg(text if prefix == "transcript" else "Source text")
    translations = {prefix[-2:]: seg(text)} if prefix != "transcript" else {}
    original = [OTHER, note(prefix, stored)]
    library.save(ID, "uploaded:audio.wav", "Sample", "el", "asr", source,
                 translations=translations, processing_metadata={"warnings": original})
    def raw():
        with sqlite3.connect(library.DB_FILE) as conn:
            return conn.execute("SELECT segments,translations,processing_metadata,updated_at FROM transcripts WHERE id=?", (ID,)).fetchone()
    before = raw()
    expected = [OTHER] + ([] if current == "safe" else [note(prefix, current)])
    assert library.get(ID)["processing_metadata"]["warnings"] == expected
    assert library.get_processing_warnings([ID])[ID] == expected
    assert raw() == before


def test_missing_valid_target_and_other_warning_are_distinguished(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    original = [note("translation_el", "nul"), OTHER, note("translation_en", "markup")]
    library.save(ID, "uploaded:audio.wav", "Sample", "en", "asr", seg("Source"),
                 translations={"el": seg("<b>λέξη</b>")}, processing_metadata={"warnings": original})
    expected = [OTHER, note("translation_el", "markup")]
    assert library.get(ID)["processing_metadata"]["warnings"] == expected
    assert library.get_processing_warnings([ID])[ID] == expected


def test_damaged_target_keeps_unknown_notice_and_refreshes_healthy_target(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    original = [note("translation_el", "nul"), OTHER, note("translation_en", "markup")]
    library.save(ID, "uploaded:audio.wav", "Sample", "en", "asr", seg("Source"),
                 translations={"el": seg("Καλημέρα"), "en": seg("Bad")},
                 processing_metadata={"warnings": original})
    with sqlite3.connect(library.DB_FILE) as conn:
        conn.execute("UPDATE transcripts SET translations=? WHERE id=?",
                     ('{"el":[{"start":0,"end":1,"text":"Καλημέρα"}],"en":null}', ID))
    data = library.get(ID)
    assert data["translations"] == {"el": seg("Καλημέρα")}
    assert note("translation_el", "nul") not in data["processing_metadata"]["warnings"]
    assert note("translation_en", "markup") in data["processing_metadata"]["warnings"]
    assert any("One saved translation" in item for item in data["processing_metadata"]["warnings"])
    assert library.get_processing_warnings([ID])[ID] == [OTHER, note("translation_en", "markup")]


def test_new_notices_keep_target_order_and_do_not_mutate_storage(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    library.save(ID, "uploaded:audio.wav", "Sample", "en", "asr", seg("Source"),
                 translations={"el": seg("<b>λέξη</b>"), "en": seg("A\0B")},
                 processing_metadata={"warnings": [OTHER]})
    expected = [OTHER, note("translation_el", "markup"), note("translation_en", "nul")]
    assert library.get(ID)["processing_metadata"]["warnings"] == expected
    assert library.get_processing_warnings([ID])[ID] == expected
    with sqlite3.connect(library.DB_FILE) as conn:
        assert conn.execute("SELECT processing_metadata FROM transcripts WHERE id=?", (ID,)).fetchone()[0] == '{"warnings":["Recognition was retried once."]}'
