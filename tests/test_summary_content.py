"""Reject non-content model output without discarding legitimate Unicode text."""
import pytest
import enhancements


@pytest.mark.parametrize("value", ["...", "— • ?", "\u200b\u200d", "\u0301\u0308", "___", "📌"])
@pytest.mark.parametrize("field", ["notes", "chapter_title", "summary", "key_points"])
def test_non_content_is_rejected(value, field):
    with pytest.raises(enhancements.EnhancementError, match="no letters or numbers"):
        if field == "notes":
            enhancements._summary_note({"notes": value}, enhancements.MAX_SUMMARY_NOTE_BYTES)
        elif field == "chapter_title":
            enhancements._summary_title({"chapter_title": value}, "el")
        else:
            response = {"summary": "The meeting ended.", "key_points": ["Η συνάντηση τελείωσε."]}
            response[field] = [value] if field == "key_points" else value
            enhancements._summary_result(response, [])


@pytest.mark.parametrize("value", ["2026", "Η Μαρία ενέκρινε τη δαπάνη.", "📌 Cost: €50", "Cafe\u0301", "5 > 3", "五"])
def test_content_is_preserved(value):
    assert enhancements._summary_note({"notes": value}, enhancements.MAX_SUMMARY_NOTE_BYTES) == value
    assert enhancements._summary_title({"chapter_title": value}, "el") == value
    assert enhancements._summary_result({"summary": value, "key_points": [value]}, []) == {"summary": value, "key_points": [value], "chapters": []}


def test_missing_title_fallback_is_preserved():
    assert enhancements._summary_title({}, "el") == "Ενότητα απομαγνητοφώνησης"
    assert enhancements._summary_title({"chapter_title": "  "}, "en") == "Transcript section"
