"""Exercise exact-source enum recovery without claiming actual-model quality."""
from copy import deepcopy
import json
from pathlib import Path

import pytest
import enhancements as e
from test_greek_summary_length_recovery import run_summary, result, length_failure, evaluator


def exposed_case():
    corpus = json.loads((Path(__file__).parent / "fixtures/summary_quality_cases.json").read_text(encoding="utf-8"))
    return next(case for case in corpus["cases"] if case["id"] == "summary-long-el-photo-archive")


def historical_reducer_case():
    """Derived source for isolating old reducer regression requests.

    Rephrase only the unselected permission-pending sentence so it does not
    activate the new lexical source-priority path. This preserves the old
    exact selected notes and reducer payload hashes; it is not the original
    captured map source. The frozen corpus itself is unchanged, and the
    exact unmodified map/reducer capture has a separate integrated regression.
    """
    case = exposed_case()
    old = "Για 6 υπήρχε άρνηση και για 12 δεν είχε ακόμη δοθεί απάντηση."
    new = "Για 6 υπήρχε άρνηση και για 12 η απάντηση εκκρεμούσε ακόμη."
    matches = [part for part in case["segments"] if old in part["text"]]
    assert len(matches) == 1 and matches[0]["text"].count(old) == 1
    matches[0]["text"] = matches[0]["text"].replace(old, new)
    return case


def test_exact_exposed_source_choices_are_bounded_and_independently_reconstructed():
    case = exposed_case()
    chunks = e._summary_source_chunks(case["segments"], source_language="el")
    assert len(chunks) == 11
    for index, group in enumerate(chunks):
        choices = e._compact_map_choices(group, case["segments"])
        if index == 5:
            assert "λανθασμένο συμπέρασμα" in e._summary_excerpt(group)
            assert not choices and not evaluator.expected_compact_map_choices(case, group)
            continue
        assert 2 <= len(choices) <= 24
        assert list(choices) == evaluator.expected_compact_map_choices(case, group)
        assert len(json.dumps(choices, ensure_ascii=False).encode()) <= 3200
        for choice in choices:
            assert len(choice) <= 220 and choice[-1] in ".!?;…"
            assert any(choice.startswith(e._summary_prefix(part)) and
                       choice[len(e._summary_prefix(part)):] in part["text"] for part in group)
    assert any("δεν αποτελούσε απόφαση δημοσίευσης" in choice
               for choice in e._compact_map_choices(chunks[0], case["segments"]))


def test_choices_keep_exact_speaker_and_consecutive_sentence_spacing():
    segments = [{"start": 0.5, "text": "Α.  Η Ελένη συμφώνησε. Δεν ενέκρινε τη δημοσίευση.",
                 "speaker": 'Speaker "A"'},
                {"start": 3.0, "text": "Η Άννα διαφώνησε. Η απόφαση εκκρεμεί."}]
    group = e._summary_source_chunks(segments, source_language="el")[0]
    choices = e._compact_map_choices(group, segments)
    prefix = e._summary_prefix(group[0])
    assert prefix + "Α.  Η Ελένη συμφώνησε." in choices
    assert prefix + "Η Ελένη συμφώνησε. Δεν ενέκρινε τη δημοσίευση." in choices
    assert "[3.0s] Η Άννα διαφώνησε. Η απόφαση εκκρεμεί." in choices
    assert not any("δημοσίευση. Η Άννα" in choice for choice in choices)


@pytest.mark.parametrize("text", ["Ατελής πρόταση", "Μια πρόταση.", "α" * 300 + ". " + "β" * 300 + ".",
                                  " ".join(f"Πρόταση {i}." for i in range(25))])
def test_ineligible_choices_keep_existing_compact_fallback(text):
    segments = [{"start": 0, "text": text}]
    group = e._summary_source_chunks(segments)[0]
    assert e._compact_map_choices(group, segments) == ()


def test_split_source_does_not_invent_complete_sentences():
    segments = [{"start": 0, "text": "Αρχή. Συνέχεια. " + "α" * 1800}]
    groups = e._summary_source_chunks(segments)
    assert len(groups) > 1
    assert all(not e._compact_map_choices(group, segments) for group in groups)


def test_bounded_recovery_preserves_full_source_and_exact_synthesis(monkeypatch):
    case = exposed_case()
    segments, events = case["segments"], []
    before = deepcopy(segments)
    chunks = e._summary_source_chunks(segments, source_language="el")
    chosen = []

    def respond(phase, request):
        if phase == "map":
            if not events:
                assert "enum" not in request["format"]["properties"]["notes"]
                return length_failure()
            choices = request["format"]["properties"]["notes"].get("enum")
            if choices is None:
                assert "λανθασμένο συμπέρασμα" in request["messages"][1]["content"]
                assert "δεν περιέγραφε πραγματική απόφαση" in request["messages"][1]["content"]
                note = "Η Δανάη διάβασε ένα λανθασμένο συμπέρασμα, όχι απόφαση."
            else:
                note = choices[0]
                chosen.append(note)
            return result(notes=note, chapter_title="Φωτογραφικό αρχείο")
        if phase == "reduce":
            return result(notes=["Συνοπτική σημείωση."])
        return result(summary="Συνοπτική δοκιμή.", key_points=["Δοκιμή."])

    summary = run_summary(monkeypatch, "el", segments, respond, events)
    calls = [event for event in events if event["kind"] == "inference"]
    assert len(chosen) == len(chunks) - 1
    assert len([event for event in calls if event["phase"] == "map"]) == len(chunks) + 1
    assert calls[0]["request"]["messages"][1] == calls[1]["request"]["messages"][1]
    assert all(event["request"]["options"]["num_predict"] == 384 for event in calls[:-1])
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    assert [chapter["start"] for chapter in summary["chapters"]] == [group[0]["start"] for group in chunks]
    assert segments == before
    for mutation in ("invented-choice", "modified-schema", "changed-source", "wrong-speaker"):
        bad = deepcopy(events)
        retry = [event for event in bad if event["kind"] == "inference"][1]
        if mutation == "invented-choice":
            retry["response_json"] = result(notes="Σύμπτυξη απόσπασματος", chapter_title="Αρχείο")
        elif mutation == "modified-schema":
            retry["request"]["format"]["properties"]["notes"]["enum"].append("Ανύπαρκτη πρόταση.")
        elif mutation == "changed-source":
            retry["request"]["messages"][1]["content"] += "X"
        else:
            retry["response_json"] = result(notes=chosen[0].replace('Speaker 2', 'Speaker 1'), chapter_title="Αρχείο")
        assert not evaluator.source_requests_preserve_source(case, chunks, bad), mutation


@pytest.mark.parametrize("notes", ["Σύμπτυξη απόσπασματος", "Η ομάδα συμφώνησε.", None, ["Αρχείο"]])
def test_non_member_recovery_stops_without_an_extra_request(monkeypatch, notes):
    events = []
    def respond(*_):
        return length_failure() if not events else result(notes=notes, chapter_title="Αρχείο")
    with pytest.raises(e.EnhancementError, match="exact source excerpt"):
        run_summary(monkeypatch, "el", exposed_case()["segments"], respond, events)
    assert len([event for event in events if event["kind"] == "inference"]) == 2
    assert events[-1]["phase"] == "unload"


@pytest.mark.parametrize("opening,closing", [("«", "»"), ("“", "”"), ('"', '"'), ("‘", "’")])
def test_quoted_claim_cannot_be_selected_without_later_correction(opening, closing):
    segments = [{"start": 1, "text": f"Η Μαρία διάβασε {opening}Δώσε άδεια σε όλους{closing}."},
                {"start": 2, "text": "Αυτό ήταν παράδειγμα λάθους. Καμία άδεια δεν δόθηκε."}]
    group = e._summary_source_chunks(segments, source_language="el")[0]
    assert not e._compact_map_choices(group, segments)
    assert not evaluator.expected_compact_map_choices({"segments": segments}, group)
    assert all(part["text"] in e._summary_excerpt(group) for part in segments)


def test_apostrophe_does_not_disable_normal_extractive_notes():
    segments = [{"start": 1, "text": "Απ’ όλα αυτά συμφώνησε μόνο ένα. Η άδεια εκκρεμεί."}]
    group = e._summary_source_chunks(segments, source_language="el")[0]
    choices = e._compact_map_choices(group, segments)
    assert len(choices) >= 2
    assert list(choices) == evaluator.expected_compact_map_choices({"segments": segments}, group)
