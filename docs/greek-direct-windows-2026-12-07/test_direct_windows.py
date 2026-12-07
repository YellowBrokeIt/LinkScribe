import json
from pathlib import Path
from unittest.mock import patch
import pytest
import direct_windows as d

fixture = next(c for c in json.loads((d.ROOT / "tests/fixtures/summary_quality_cases.json").read_text())["cases"] if c["id"] == d.CASE)


def test_full_source_coverage_and_bounds():
    groups = d.plan(fixture["segments"])
    assert len(groups) == 7
    assert [p["source_index"] for g in groups for p in g] == list(range(20))
    assert [p["text"] for g in groups for p in g] == [s["text"] for s in fixture["segments"]]
    assert all(len(d.e._summary_excerpt(g).encode()) <= 3200 for g in groups)
    assert groups[-1][0]["source_index"] == 19


@pytest.mark.parametrize("response", [
    {"summary": "Η ομάδα δεν ολοκλήρωσε τον έλεγ", "chapter_title": "Έλεγχος"},
    {"summary": "α" * 901 + ".", "chapter_title": "Έλεγχος"},
    {"summary": "Η ομάδα συζήτησε.", "chapter_title": ""},
    {"summary": "Η ομάδα συζήτησε.", "chapter_title": "Η ομάδα συζήτησε."},
    {"summary": "Η ομάδα συζήτησε.", "chapter_title": "Έλεγχος", "extra": 1},
    {"summary": None, "chapter_title": "Έλεγχος"},
])
def test_bad_window(response):
    with pytest.raises(ValueError):
        d.admit(response, d.plan(fixture["segments"])[0])


def test_actual_historical_truncated_fact_rejected():
    # The first window experiment returned this exact 160-character fragment.
    response = {"summary": "Μερικές εικόνες δεν είχαν ασφαλή χρονολογία, η στολή ενός αθλητή ή το χρώμα μιας πινακίδας μπορούσαν να βοηθήσουν την έρευνα, αλλά δεν αρκούσαν για βέβαιη ημερο", "chapter_title": "Χρονολογία"}
    assert len(response["summary"]) == 160
    with pytest.raises(ValueError, match="Incomplete"):
        d.admit(response, d.plan(fixture["segments"])[0])


def test_incomplete_coverage_never_composed():
    with pytest.raises(ValueError, match="incomplete"):
        d.compose({0: ("Πρώτο.", {"start": 0, "title": "Πρώτο"})}, 2)


def test_ordered_composition_no_extra_inference():
    groups = d.plan(fixture["segments"])
    seen = []
    def reply(prompt, text, **kwargs):
        i = [d.e._summary_excerpt(g) for g in groups].index(text)
        assert "maxLength" not in repr(kwargs["response_schema"])
        seen.append(i)
        return {"summary": f"Η ομάδα συζήτησε το θέμα {i}.", "chapter_title": f"Θέμα {i}"}
    with patch.object(d.e, "_summary_call", side_effect=reply), patch.object(d.e, "_ollama_unload", create=True):
        result = d.run(fixture["segments"], lambda *_: None)
    assert seen == [0, 6, 1, 2, 3, 4, 5]
    assert result["summary"] == "\n\n".join(result["key_points"])
    assert [c["start"] for c in result["chapters"]] == [g[0]["start"] for g in groups]
    assert len(result["key_points"]) == 7


def test_reject_unsupported_window_count():
    with pytest.raises(ValueError, match="count"):
        d.plan([{"start": 0, "text": "Μικρό κείμενο."}])
