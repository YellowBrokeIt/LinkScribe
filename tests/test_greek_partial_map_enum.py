"""Preserve complete adjacent source facts within the existing enum budget."""
import json
from copy import deepcopy

import enhancements as e
from test_greek_summary_extractive_recovery import exposed_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary


def test_actual_archive_count_and_financial_qualifications_are_selectable():
    case = exposed_case()
    chunks = e._summary_source_chunks(case["segments"], source_language="el")
    counts = e._compact_map_choices(chunks[0], case["segments"])
    finances = e._compact_map_choices(chunks[3], case["segments"])
    assert any("24 επιπλέον" in x and "72" in x and "ανθρώπους ή αγώνες" in x for x in counts)
    assert any("€215" in x and "€128.40" in x and "δεν είχε ακόμη γίνει δεκτή" in x for x in finances)
    assert any("€128.40" in x and "Δεν είχε πραγματοποιηθεί πληρωμή" in x for x in finances)
    for group, choices in [(chunks[0], counts), (chunks[3], finances)]:
        assert list(choices) == evaluator.expected_compact_map_choices(case, group)
        assert len(choices) <= 24 and len(json.dumps(choices, ensure_ascii=False).encode()) <= 3200


def test_partial_enum_preserves_all_single_choices_and_complete_pairs():
    # Twenty singles fit but not all nineteen possible pairs. No truncation
    # of any source sentence, and no removal of a single choice to fit a pair.
    sentences = [f"Δοκιμή {i} με άδεια." for i in range(20)]
    segments = [{"start": 0.5, "text": " ".join(sentences), "speaker": "A"}]
    group = e._summary_source_chunks(segments, source_language="el")[0]
    prefix = e._summary_prefix(group[0])
    choices = e._compact_map_choices(group, segments)
    singles = [prefix + sentence for sentence in sentences]
    assert list(choices[:20]) == singles
    assert list(choices[20:]) == [prefix + " ".join(sentences[i:i+2]) for i in range(4)]
    assert len(choices) == 24
    assert list(choices) == evaluator.expected_compact_map_choices({"segments": segments}, group)


def test_newly_admitted_pair_reaches_synthesis_observer(monkeypatch):
    case = exposed_case()
    segments = deepcopy(case["segments"])
    events = []
    seen = []

    def respond(phase, request):
        if phase == "map":
            if not events:
                return length_failure()
            options = request["format"]["properties"]["notes"].get("enum")
            if options is None:
                return result(notes="Η Δανάη διάβασε ένα λανθασμένο συμπέρασμα, όχι απόφαση.", chapter_title="Αρχείο")
            # Select the newly available complete numeric/qualification pair.
            choice = next((x for x in options if "€215" in x and "€128.40" in x), options[0])
            if "€215" in choice and "€128.40" in choice:
                seen.append(choice)
            return result(notes=choice, chapter_title="Αρχείο")
        if phase == "reduce":
            return result(notes=["Σύντομη δοκιμαστική σημείωση."])
        return result(summary="Συνοπτική δοκιμή.", key_points=["Δοκιμή."])

    run_summary(monkeypatch, "el", segments, respond, events)
    assert len(seen) == 1
    chunks = e._summary_source_chunks(segments, source_language="el")
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    assert evaluator.synthesis_inputs_preserved(chunks, evaluator.effective_summary_requests(case, events, chunks))
    bad = deepcopy(events)
    for event in bad:
        spec = event["request"].get("format", {}).get("properties", {}).get("notes", {})
        if seen[0] in spec.get("enum", []):
            spec["enum"].remove(seen[0])
            break
    assert not evaluator.source_requests_preserve_source(case, chunks, bad)
    assert segments == case["segments"]
