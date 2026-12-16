"""Bound the final Greek recovery generation without altering source or retry limits."""
from copy import deepcopy
import json

import pytest
import enhancements as e
import evaluate_summary_quality as qa
from test_greek_summary_length_recovery import length_failure, result, run_summary, source


def run_final(monkeypatch, fields, events, *, compact=True):
    segments = source()
    original = deepcopy(segments)

    def respond(phase, request):
        if phase == "map":
            if compact and not events:
                return length_failure()
            return result(notes="Η ομάδα συζήτησε το πρόγραμμα.", chapter_title="Πρόγραμμα")
        assert phase == "synthesis"
        return result(**fields)

    answer = run_summary(monkeypatch, "el", segments, respond, events)
    assert segments == original
    return answer


def test_compact_final_schema_and_public_result(monkeypatch):
    events = []
    fields = {"summary": "Η ομάδα συζήτησε το πρόγραμμα. Η δημοσίευση εκκρεμεί.",
              "key_points": ["Η Δανάη είπε «Δεν εγκρίθηκε.»", "Η συνάντηση δεν έχει γίνει."]}
    answer = run_final(monkeypatch, fields, events)
    final = next(x for x in events if x["phase"] == "synthesis")
    request = final["request"]
    assert request["format"] == qa.expected_greek_compact_synthesis_schema()
    assert request["options"]["num_predict"] == 2048 and final["timeout_seconds"] == 240
    assert request["options"]["num_ctx"] == 8192
    system = request["messages"][0]["content"]
    assert "35–45 words" in system and "8–14 words" in system
    assert "Keep material qualifications" in system
    assert "false quoted examples" in system
    assert "Speaker labels are annotations" in system
    assert "actors, quantities, negation, exact permission actions" in system
    assert system.endswith("Write every output text field in Greek. Return only JSON matching the schema.")
    assert answer == {**fields, "chapters": [{"start": 0.0, "title": "Πρόγραμμα"},
                                          {"start": 10.0, "title": "Πρόγραμμα"}]}
    assert [x["phase"] for x in events if x["kind"] == "inference"] == ["map", "map", "map", "synthesis"]
    case = {"source_language": "el", "segments": source()}
    chunks = e._summary_source_chunks(case["segments"], source_language="el")
    effective = qa.effective_summary_requests(case, events, chunks)
    assert qa.source_requests_preserve_source(case, chunks, events)
    assert qa.synthesis_inputs_preserved(chunks, effective)
    assert events[-1]["phase"] == "unload"


@pytest.mark.parametrize("fields", [
    {"summary": "α" * 418 + ".", "key_points": ["Έγινε σχεδιασμός."]},
    {"summary": "α" * 418 + ".»", "key_points": ["Έγινε σχεδιασμός."]},
    {"summary": "Έγινε σχεδιασμός.", "key_points": ["α" * 158 + "."]},
    {"summary": "Έγινε σχεδιασμός.", "key_points": ["α" * 158 + ".»"]},
    {"summary": "Η συνάντηση έγινε αλλά", "key_points": ["Έγινε σχεδιασμός."]},
    {"summary": "Έγινε σχεδιασμός.", "key_points": ["Η Δανάη εκκρ..."]},
    {"summary": "Έγινε σχεδιασμός.", "key_points": ["Η Δανάη εκκρ…."]},
    {"summary": "Έγινε σχεδιασμός.\nΗ συνάντηση εκκρεμεί.", "key_points": ["Έγινε σχεδιασμός."]},
    {"summary": "Έγινε σχεδιασμός.", "key_points": ["Η Δανάη θα"]},
    {"summary": "Έγινε σχεδιασμός.", "key_points": ["Έγινε σχεδιασμός."], "extra": "x"},
])
def test_compact_final_rejects_incomplete_or_unbounded_generation(monkeypatch, fields):
    events = []
    with pytest.raises(e.EnhancementError, match="compact Greek synthesis"):
        run_final(monkeypatch, fields, events)
    assert sum(x["phase"] == "synthesis" for x in events) == 1
    assert events[-1]["phase"] == "unload"
    final = next(x for x in events if x["phase"] == "synthesis")
    assert not qa.compact_synthesis_contract(final)


def test_noncompact_long_greek_keeps_existing_result_contract(monkeypatch):
    events = []
    # The new bounded generation envelope is scoped to the length-recovery
    # path, not an alteration of the ordinary saved summary format.
    fields = {"summary": "Η ομάδα συζήτησε το πρόγραμμα.", "key_points": ["Εκκρεμότητα"]}
    assert run_final(monkeypatch, fields, events, compact=False)["key_points"] == fields["key_points"]
    final = next(x for x in events if x["phase"] == "synthesis")
    assert final["request"]["format"] == e._summary_result_schema()
    assert "35–45 words" not in final["request"]["messages"][0]["content"]


def test_independent_observer_detects_changed_final_contract(monkeypatch):
    events = []
    fields = {"summary": "Έγινε σχεδιασμός.", "key_points": ["Η συνάντηση εκκρεμεί."]}
    run_final(monkeypatch, fields, events)
    case = {"source_language": "el", "segments": source()}
    chunks = e._summary_source_chunks(case["segments"], source_language="el")
    for defect in ("schema", "timeout", "predict", "response"):
        changed = deepcopy(events)
        final = next(x for x in changed if x["phase"] == "synthesis")
        if defect == "schema":
            final["request"]["format"] = e._summary_result_schema()
        elif defect == "timeout":
            final["timeout_seconds"] += 1
        elif defect == "predict":
            final["request"]["options"]["num_predict"] += 1
        else:
            final["response_json"]["message"]["content"] = json.dumps({**fields, "summary": "Ατελής"})
        assert qa.effective_summary_requests(case, changed, chunks) is None


@pytest.mark.parametrize("closing,speakers", [(False, False), (False, True), (True, False), (True, True)])
def test_compact_prompt_is_smaller_and_preserves_conditional_grounding(closing, speakers):
    normal = e._greek_synthesis_prompt(has_closing_source=closing, has_speakers=speakers)
    compact = e._greek_synthesis_prompt(has_closing_source=closing, has_speakers=speakers, compact=True)
    # Bound prompt bytes without discarding evidence, changing the model or
    # relaxing the independently validated output schema.
    assert len(compact.encode()) < len(normal.encode()) * 0.6
    assert ("not a new event" in compact) is closing
    assert ("Speaker labels are annotations" in compact) is speakers
    for phrase in ("all chronological notes", "8 distinct key_points", "Keep material qualifications",
                   "actors, quantities, negation, exact permission actions", "record, publish, use, disclose",
                   "completed, planned or pending", "later corrections prevail", "false quoted examples",
                   "Never invent recipients, owners, responsibilities or causal links", "No task/schema descriptions",
                   "Write every output text field in Greek"):
        assert phrase in compact
