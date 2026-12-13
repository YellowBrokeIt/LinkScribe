"""Grouped final Greek trial: eliminate model-supplied references, not validation."""
from copy import deepcopy
import pytest
import enhancements as e

GOOD = {
    "sentences": ["Η ομάδα συζήτησε το αρχείο.", "Η δημοσίευση εκκρεμεί."],
    "key_points": ["Η αίθουσα δεν έχει εγκριθεί.", "Η προσφορά παραμένει υπό εξέταση."],
}


def test_grouped_final_projects_every_fact_once():
    raw = deepcopy(GOOD)
    assert e._project_greek_grouped_final(raw) == {
        "summary": " ".join(GOOD["sentences"]),
        "key_points": GOOD["sentences"] + GOOD["key_points"],
    }
    assert raw == GOOD


@pytest.mark.parametrize("bad", [
    None, {}, {"sentences": ["Η ομάδα συζήτησε το αρχείο."], "summary_ids": [3, 4], "key_points": [1, 2]},
    {**GOOD, "sentences": []}, {**GOOD, "sentences": GOOD["sentences"][:1]},
    {**GOOD, "key_points": []}, {**GOOD, "key_points": [1]},
    {**GOOD, "key_points": [True]}, {**GOOD, "key_points": ["Η προσφορά"]},
    {**GOOD, "key_points": ["Η δημοσίευση εκκρεμεί."]},
    {**GOOD, "key_points": ["Η ΔΗΜΟΣΊΕΥΣΗ ΕΚΚΡΕΜΕΊ!"]},
    {**GOOD, "key_points": ["Η ομάδα\nσυζήτησε."]},
    {**GOOD, "key_points": ["Η" * 158 + "."]},
    {**GOOD, "sentences": ["Α" * 145 + ".", "Β" * 145 + ".", "Γ" * 145 + "."]},
    {**GOOD, "key_points": ["Η ομάδα αποφάσισε…."]},
    {**GOOD, "key_points": ["Η ομάδα αποφάσισε.", "Η προσφορά εκκρεμεί.", "Η συνάντηση άρχισε.", "Η συνάντηση τελείωσε.", "Η αίθουσα άνοιξε."]},
])
def test_invalid_grouped_final_fails_closed(bad):
    with pytest.raises(e.EnhancementError):
        e._project_greek_grouped_final(bad)


def test_grouped_schema_has_no_model_reference_fields_and_keeps_prose_bounds():
    schema = e._greek_grouped_final_schema()
    assert set(schema["properties"]) == {"sentences", "key_points"}
    assert sum(spec["maxItems"] for spec in schema["properties"].values()) == e.MAX_SUMMARY_KEY_POINTS
    assert all(spec["items"] == e._greek_compact_synthesis_schema()["properties"]["key_points"]["items"]
               for spec in schema["properties"].values())
    assert not schema["additionalProperties"]
