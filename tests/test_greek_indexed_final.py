"""Experimental final synthesis: reuse sentences, never trim or lose references."""
from copy import deepcopy
import pytest
import enhancements as e
from test_greek_compact_synthesis import run_final


def fields():
    return {"sentences": ["Η ομάδα συζήτησε το πρόγραμμα.", "Η δημοσίευση εκκρεμεί.",
                          "Η συνάντηση δεν έχει γίνει."],
            "summary_ids": [1, 2], "key_points": [2, 3]}


def test_indexed_final_projects_without_rewriting(monkeypatch):
    monkeypatch.setenv("LINKSCRIBE_EXPERIMENT_GREEK_INDEXED_SYNTHESIS", "1")
    events = []
    raw = fields()
    answer = run_final(monkeypatch, raw, events)
    final = next(x for x in events if x["phase"] == "synthesis")
    assert final["request"]["format"] == e._greek_indexed_final_schema()
    assert final["request"]["options"]["num_predict"] == 2048
    assert final["timeout_seconds"] == 240
    assert "summary_ids" in final["request"]["messages"][0]["content"]
    assert answer["summary"] == " ".join(raw["sentences"][:2])
    assert answer["key_points"] == raw["sentences"][1:]
    assert len(answer["chapters"]) == 2
    assert events[-1]["phase"] == "unload"


@pytest.mark.parametrize("change", [
    {"summary_ids": [True, 2]}, {"summary_ids": [0, 2]}, {"summary_ids": [1, 1]},
    {"summary_ids": [2]}, {"summary_ids": [1, 4]}, {"key_points": [False, 3]},
    {"key_points": [2, 2]}, {"key_points": [2, 4]}, {"key_points": []},
    {"sentences": ["Η ομάδα συζήτησε.", "Η ομάδα συζήτησε.", "Η συνάντηση εκκρεμεί."]},
    {"sentences": ["Η ομάδα συζήτησε.", "Ατελής", "Η συνάντηση εκκρεμεί."]},
    {"sentences": ["Η ομάδα συζήτησε.", "α" * 158 + ".", "Η συνάντηση εκκρεμεί."]},
    {"sentences": ["Η ομάδα συζήτησε.", "Η Δανάη εκκρ….", "Η συνάντηση εκκρεμεί."]},
    {"extra": "x"},
])
def test_invalid_projection_rejected(change):
    with pytest.raises(e.EnhancementError):
        e._project_greek_indexed_final({**fields(), **change})


def test_joined_summary_bound_is_unchanged():
    raw = {"sentences": [f"Η ομάδα {i} " + "α" * 140 + "." for i in range(3)],
           "summary_ids": [1, 2, 3], "key_points": [1, 2, 3]}
    with pytest.raises(e.EnhancementError, match="compact Greek synthesis"):
        e._project_greek_indexed_final(raw)


def test_unset_trial_keeps_old_request(monkeypatch):
    monkeypatch.delenv("LINKSCRIBE_EXPERIMENT_GREEK_INDEXED_SYNTHESIS", raising=False)
    events = []
    answer = run_final(monkeypatch, {"summary": "Η ομάδα συζήτησε.",
                                    "key_points": ["Η δημοσίευση εκκρεμεί."]}, events)
    final = next(x for x in events if x["phase"] == "synthesis")
    assert final["request"]["format"] == e._greek_compact_synthesis_schema()
    assert answer["summary"] == "Η ομάδα συζήτησε."
