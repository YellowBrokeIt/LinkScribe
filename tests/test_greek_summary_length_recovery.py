"""Bound the one Greek intermediate retry; no actual-model quality claim."""
from copy import deepcopy
import json
from pathlib import Path
import sys

import pytest
import enhancements

sys.path.insert(0, str(Path(__file__).parent))
import evaluate_summary_quality as evaluator


def run_summary(monkeypatch, language, source, respond, events):
    monkeypatch.setenv("LINKSCRIBE_OLLAMA_MODEL", "unit-model")
    monkeypatch.delenv("LINKSCRIBE_OLLAMA_RETAIN_MODELS", raising=False)

    def transport(path, request, *, timeout):
        assert path == "/api/chat"
        control = enhancements.is_ollama_control_request(request)
        phase = evaluator.summary_request_phase(request, control=control)
        response = ({"done": True, "done_reason": "unload"} if control
                    else respond(phase, request))
        events.append({"kind": "control" if control else "inference", "phase": phase,
                       "request": deepcopy(request), "timeout_seconds": timeout,
                       "response_json": deepcopy(response), "response_evidence_available": True})
        return response

    monkeypatch.setattr(enhancements, "local_ollama_json", transport)
    return enhancements.summarize_segments(source, language)


def result(**fields):
    return {"done": True, "done_reason": "stop", "message": {"content": json.dumps(fields, ensure_ascii=False)}}


def length_failure():
    return {"done": True, "done_reason": "length", "eval_count": 384,
            "message": {"content": '{"notes":"Ατελής απάντηση'}}


def source(count=2):
    return [{"start": float(i * 10), "text": f"SOURCE_{i} " + "α" * 1050,
             "speaker": "Speaker 1"} for i in range(count)]


def test_first_map_length_retries_once_and_uses_compact_schema_thereafter(monkeypatch):
    segments, events = source(), []
    before = deepcopy(segments)
    def respond(phase, request):
        if phase == "map":
            if not events:
                return length_failure()
            assert request["format"]["properties"]["notes"]["maxLength"] == 220
            assert request["format"]["properties"]["chapter_title"]["maxLength"] == 60
            return result(notes="Συγκεκριμένα στοιχεία.", chapter_title="Ενότητα")
        assert phase == "synthesis"
        assert request["options"]["num_predict"] == 2048
        assert "Ατελής απάντηση" not in request["messages"][-1]["content"]
        return result(summary="Συγκεκριμένα στοιχεία.", key_points=["Ενότητα."])
    summary = run_summary(monkeypatch, "el-GR", segments, respond, events)
    inference = [e for e in events if e["kind"] == "inference"]
    assert [e["phase"] for e in inference] == ["map", "map", "map", "synthesis"]
    assert inference[0]["request"]["messages"][1] == inference[1]["request"]["messages"][1]
    compact = inference[1]["request"]["messages"][0]["content"]
    assert compact != inference[0]["request"]["messages"][0]["content"]
    assert "Μην αντιγράφεις την εισαγωγή" in compact and "με δικά σου λόγια" in compact
    assert len(compact) < len(inference[0]["request"]["messages"][0]["content"])
    assert inference[2]["request"]["messages"][0]["content"] == compact
    assert all(e["request"]["options"]["num_predict"] == 384 for e in inference[:-1])
    assert [c["start"] for c in summary["chapters"]] == [0.0, 10.0]
    assert segments == before
    assert events[-1]["phase"] == "unload"
    resident = 0
    for e in events:
        resident = 0 if e["kind"] == "control" else resident + 1
        assert resident <= 2
    case = {"segments": segments, "source_language": "el"}
    chunks = enhancements._summary_source_chunks(segments, source_language="el")
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    for mutation in ("changed_source", "changed_model", "changed_budget", "duplicate_failure", "noncompact_later", "oversized_note", "changed_retry_prompt", "changed_later_prompt", "missing_later_messages"):
        bad = deepcopy(events)
        calls = [e for e in bad if e["kind"] == "inference"]
        if mutation == "changed_source":
            calls[1]["request"]["messages"][-1]["content"] += "X"
        elif mutation == "changed_model":
            calls[1]["request"]["model"] = "other"
        elif mutation == "changed_budget":
            calls[1]["request"]["options"]["num_predict"] = 385
        elif mutation == "duplicate_failure":
            calls[1]["response_json"] = length_failure()
        elif mutation == "noncompact_later":
            calls[2]["request"]["format"] = deepcopy(calls[0]["request"]["format"])
        elif mutation == "changed_retry_prompt":
            calls[1]["request"]["messages"][0]["content"] = calls[0]["request"]["messages"][0]["content"]
        elif mutation == "changed_later_prompt":
            calls[2]["request"]["messages"][0]["content"] += "X"
        elif mutation == "missing_later_messages":
            calls[2]["request"]["messages"] = []
        else:
            calls[1]["response_json"] = result(notes="α" * 221, chapter_title="Ενότητα")
        assert not evaluator.source_requests_preserve_source(case, chunks, bad), mutation
    assert not evaluator.source_requests_preserve_source({**case, "source_language": "en"}, chunks, events)


def test_reduction_length_failure_gets_same_bounded_recovery(monkeypatch):
    segments, events = source(5), []
    def respond(phase, request):
        if phase == "map":
            i = len([e for e in events if e["phase"] == "map"])
            return result(notes=f"MARKER_{i} " + "α" * 400, chapter_title="Ενότητα")
        if phase == "reduce":
            if not any(e["phase"] == "reduce" for e in events):
                return length_failure()
            assert request["format"]["properties"]["notes"]["items"]["maxLength"] == 100
            import re
            return result(notes=[" ".join(re.findall(r"MARKER_\d+", request["messages"][-1]["content"])) + "."])
        assert phase == "synthesis"
        import re
        markers = re.findall(r"MARKER_\d+", request["messages"][-1]["content"])
        return result(summary=" ".join(markers) + ".", key_points=["Ενότητα."])
    summary = run_summary(monkeypatch, "el", segments, respond, events)
    assert all(f"MARKER_{i}" in summary["summary"] for i in range(5))
    assert evaluator.source_requests_preserve_source({"segments": segments, "source_language": "el"},
                                                     enhancements._summary_source_chunks(segments, source_language="el"), events)


@pytest.mark.parametrize("language,short,expected", [("el", False, 2), ("en", False, 1), ("el", True, 1)])
def test_second_length_failure_or_uneligible_stage_stops(monkeypatch, language, short, expected):
    events = []
    segments = [{"start": 0.0, "text": "Short transcript."}] if short else source()
    with pytest.raises(enhancements.EnhancementError, match="response limit"):
        run_summary(monkeypatch, language, segments, lambda *_: length_failure(), events)
    assert sum(e["kind"] == "inference" for e in events) == expected
    assert events[-1]["phase"] == "unload"


@pytest.mark.parametrize("fields", [{"notes": "α" * 221, "chapter_title": "Ενότητα"},
                                    {"notes": "Στοιχεία", "chapter_title": "α" * 61},
                                    {"notes": "Στοιχεία"}])
def test_compact_schema_violation_is_not_truncated_or_retried(monkeypatch, fields):
    events = []
    def respond(*_):
        return length_failure() if not events else result(**fields)
    with pytest.raises(enhancements.EnhancementError, match="compact summary notes"):
        run_summary(monkeypatch, "el", source(), respond, events)
    assert sum(e["kind"] == "inference" for e in events) == 2
    assert events[-1]["phase"] == "unload"
