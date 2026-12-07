"""Bounded replay of original closing evidence; no simulated model quality claim."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest
import enhancements

sys.path.insert(0, str(Path(__file__).parent))
import evaluate_summary_quality as evaluator

MARKER = "\n\n[Original closing transcript excerpt]\n"


def event(phase, content, notes=None):
    return {"kind": "inference", "phase": phase,
            "request": {"messages": [{"role": "user", "content": content}]},
            "response_evidence_available": True,
            "response_json": {"done": True, "done_reason": "stop", "message": {
                "content": json.dumps({"notes": notes}, ensure_ascii=False)}}}


def test_original_closing_evidence_reaches_final_model_without_an_extra_call(monkeypatch):
    source = [{"start": 0, "text": "The first proposed date was provisional. " * 70},
              {"start": 120, "text": "The final date was accepted; the event has not happened.",
               "speaker": 'Reader "B"\nUnknown role'}]
    # Make the first segment independently fill the source budget.
    source[0]["text"] += "Extra context. " * 30
    original = deepcopy(source)
    calls = []

    def reply(payload):
        calls.append(payload)
        properties = payload["response_schema"]["properties"]
        if "notes" in properties:
            # Simulate the observed omission: the note mentions acceptance but
            # drops the explicit fact that the event has not happened.
            return {"notes": "The date was accepted.", "chapter_title": "Planning"}
        return {"summary": "Synthetic response.", "key_points": ["A protocol test."]}

    monkeypatch.setattr(enhancements, "_ollama", reply)
    result = enhancements.summarize_segments(source, "en")
    chunks = enhancements._summary_source_chunks(source)
    assert len(chunks) > 1 and len(calls) == len(chunks) + 1
    expected_notes = "\n\n".join(["The date was accepted."] * len(chunks))
    actual = calls[-1]["messages"][-1]["content"]
    assert actual == expected_notes + MARKER + enhancements._summary_excerpt(chunks[-1])
    assert "the event has not happened." in actual
    assert json.dumps(source[-1]["speaker"], ensure_ascii=False) in actual
    assert "not a separate event" in calls[-1]["messages"][0]["content"]
    assert source == original
    assert [c["start"] for c in result["chapters"]] == list(dict.fromkeys(c[0]["start"] for c in chunks))


@pytest.mark.parametrize("language_text", ["Pending.", "Δεν έχει γίνει.", "未完了。"])
def test_utf8_boundary_keeps_all_notes_and_whole_closing_excerpt_or_none(language_text):
    closing = [{"start": 12, "text": language_text, "speaker": "Ομιλητής"}]
    excerpt = enhancements._summary_excerpt(closing)
    remaining = 3200 - len((MARKER + excerpt).encode("utf-8"))
    # Greek characters consume two bytes each; ASCII tail permits an exact boundary.
    text = "α" * (remaining // 2) + "x" * (remaining % 2)
    expected = text + MARKER + excerpt
    assert len(expected.encode("utf-8")) == 3200
    assert enhancements._summary_synthesis_input([text], closing) == (expected, True)
    assert enhancements._summary_synthesis_input([text + "x"], closing) == (text + "x", False)
    assert enhancements._summary_synthesis_input([text], [{"start": 12, "text": "  "}]) == (text, False)


def test_evaluator_rejects_lost_or_changed_notes_and_closing_source():
    chunks = [[{"start": 1, "text": "First."}],
              [{"start": 2, "text": "Pending, not completed.", "speaker": "Reader"}]]
    notes = ["Earlier plan.", "Final plan."]
    requests = [event("map", evaluator.expected_source_request(group), note)
                for group, note in zip(chunks, notes)]
    expected = "\n\n".join(notes) + MARKER + evaluator.expected_source_request(chunks[-1])
    requests.append(event("synthesis", expected))
    assert evaluator.synthesis_inputs_preserved(chunks, requests)
    for wrong in ("\n\n".join(notes), expected.replace("Earlier plan.", "Changed plan."),
                  expected.replace("Pending, not completed.", "Completed.")):
        changed = deepcopy(requests)
        changed[-1]["request"]["messages"][-1]["content"] = wrong
        assert not evaluator.synthesis_inputs_preserved(chunks, changed)


def test_evaluator_accepts_exact_reductions_and_rejects_changed_reduction_input():
    chunks = [[{"start": i, "text": "Source."}] for i in range(3)]
    notes = [f"Note{i} " + "α" * 400 for i in range(3)]
    # Use four maps to require one reduction round under the 3200-byte bound.
    chunks.append([{"start": 3, "text": "Last."}])
    notes.append("Note3 " + "α" * 400)
    requests = [event("map", evaluator.expected_source_request(group), note)
                for group, note in zip(chunks, notes)]
    requests += [event("reduce", "\n\n".join(notes[:3]), "Note0 Note1 Note2")]
    requests.append(event("synthesis", "Note0 Note1 Note2\n\n" + notes[3] + MARKER + "[3.0s] Last."))
    assert evaluator.synthesis_inputs_preserved(chunks, requests)
    changed = deepcopy(requests)
    changed[4]["request"]["messages"][-1]["content"] = notes[0]
    assert not evaluator.synthesis_inputs_preserved(chunks, changed)
    changed = deepcopy(requests)
    changed.insert(-1, event("reduce", notes[3], "Note3"))
    changed[-1]["request"]["messages"][-1]["content"] = "Note0 Note1 Note2\n\nNote3" + MARKER + "[3.0s] Last."
    assert not evaluator.synthesis_inputs_preserved(chunks, changed)


def test_evaluator_rejects_chunker_changed_speaker_even_if_request_matches_chunk():
    case = {"segments": [{"start": 1, "text": "First.", "speaker": "Reader A"}]}
    for label in ("Reader B", ""):
        chunks = [[{"start": 1, "source_index": 0, "text": "First.", "speaker": label}]]
        assert not evaluator.source_requests_preserve_source(
            case, chunks, [event("direct", evaluator.expected_source_request(chunks[0]))])


def test_evaluator_accepts_notes_only_when_whole_closing_excerpt_cannot_fit():
    chunks = [[{"start": 1, "text": "First."}],
              [{"start": 2, "text": "α" * 1550, "speaker": "Reader"}]]
    notes = ["Earlier plan.", "Final plan remains pending."]
    requests = [event("map", evaluator.expected_source_request(group), note)
                for group, note in zip(chunks, notes)]
    # The entire excerpt plus marker would exceed the original 3200-byte cap.
    notes_only = "\n\n".join(notes)
    assert len((notes_only + MARKER + evaluator.expected_source_request(chunks[-1])).encode("utf-8")) > 3200
    requests.append(event("synthesis", notes_only))
    assert evaluator.synthesis_inputs_preserved(chunks, requests)
    requests[-1]["request"]["messages"][-1]["content"] += MARKER + "α"
    assert not evaluator.synthesis_inputs_preserved(chunks, requests)


def test_greek_length_recovery_and_synthesis_evidence_work_together(monkeypatch):
    source = [{"start": 0, "text": "α" * 1300},
              {"start": 10, "text": "β" * 1300},
              {"start": 20, "text": "Η συνάντηση δεν έχει γίνει.", "speaker": "Ομιλητής 2"}]
    requests = []
    monkeypatch.setenv("LINKSCRIBE_OLLAMA_MODEL", "unit-model")
    monkeypatch.delenv("LINKSCRIBE_OLLAMA_RETAIN_MODELS", raising=False)

    def transport(path, request, *, timeout):
        assert path == "/api/chat"
        control = enhancements.is_ollama_control_request(request)
        phase = evaluator.summary_request_phase(request, control=control)
        if control:
            response = {"done": True, "done_reason": "unload"}
        elif not requests:
            response = {"done": True, "done_reason": "length", "eval_count": 384,
                        "message": {"content": '{"notes":"Ατελής απάντηση'}}
        else:
            if phase == "map":
                assert request["format"]["properties"]["notes"]["maxLength"] == 220
                fields = {"notes": "Έγινε σχεδιασμός.", "chapter_title": "Σχεδιασμός"}
            else:
                assert phase == "synthesis"
                assert "Η συνάντηση δεν έχει γίνει." in request["messages"][-1]["content"]
                fields = {"summary": "Η συνάντηση προγραμματίστηκε.", "key_points": ["Δεν έχει γίνει."]}
            response = {"done": True, "done_reason": "stop", "message": {
                "content": json.dumps(fields, ensure_ascii=False)}}
        requests.append({"kind": "control" if control else "inference", "phase": phase,
                         "request": deepcopy(request), "timeout_seconds": timeout,
                         "response_json": deepcopy(response), "response_evidence_available": True})
        return response

    monkeypatch.setattr(enhancements, "local_ollama_json", transport)
    enhancements.summarize_segments(source, "el")
    case = {"segments": source, "source_language": "el"}
    chunks = enhancements._summary_source_chunks(source, source_language="el")
    effective = evaluator.effective_summary_requests(case, requests)
    assert [item["phase"] for item in effective] == ["map"] * len(chunks) + ["synthesis"]
    assert evaluator.source_requests_preserve_source(case, chunks, requests)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    assert requests[-1]["phase"] == "unload"
