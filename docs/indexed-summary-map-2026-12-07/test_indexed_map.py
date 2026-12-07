"""Deterministic controls, not actual inference or language approval."""
import json
from copy import deepcopy
import re
import sys

import pytest
import indexed_map as m


def test_exact_original_source_and_all_exposed_anchors_are_feasible():
    _, case = m.load_case()
    original = deepcopy(case)
    windows = m.screen_windows(case["segments"])
    for w, ids in zip(windows, ([2, 6, 11], [2, 3, 6, 10, 13, 14])):
        assert len(w["message"].encode()) <= 3200
        expected = "\n".join(m.e._summary_prefix(case["segments"][i]) + case["segments"][i]["text"] for i in w["indices"])
        assert re.sub(r"\[[0-9]+\] ", "", w["message"]) == expected
        for row in w["rows"]:
            segment = case["segments"][row["source_index"]]
            assert row["note"] == m.e._summary_prefix(segment) + segment["text"][row["start"]:row["end"]]
        selected = m.admit(w, {"ids": list(reversed(ids))})
        assert [row["id"] for row in selected] == ids
        assert all(m.coverage(w, selected).values())
    assert case == original


@pytest.mark.parametrize("reply", [None, {}, {"ids": []}, {"ids": [True]}, {"ids": [1.0]}, {"ids": ["1"]},
                                  {"ids": [1, 1]}, {"ids": [99]}, {"ids": list(range(1, 8))}, {"ids": [1], "text": "invented"}])
def test_invalid_ids_fail_closed(reply):
    _, case = m.load_case()
    with pytest.raises(ValueError):
        m.admit(m.screen_windows(case["segments"])[0], reply)


@pytest.mark.parametrize("text", ["Αρχή. Ατελές", "«Παράδειγμα». Διόρθωση.", "[1] Εισαγωγή.", "α" * 1700 + "."])
def test_unsupported_source_is_not_silently_truncated(text):
    with pytest.raises(ValueError):
        m.plan([{"start": 0, "text": text}], [0])


def test_total_selected_byte_bound():
    w = m.plan([{"start": 0, "text": ("α" * 250 + ". ") * 6}], [0])
    with pytest.raises(ValueError, match="note bound"):
        m.admit(w, {"ids": [1, 2, 3, 4]})


def test_actual_transport_contract_and_cleanup_with_synthetic_ids(monkeypatch, tmp_path):
    path = tmp_path / "report.json"
    monkeypatch.setattr(sys, "argv", ["indexed_map", str(path), "--live"])
    monkeypatch.setenv("LINKSCRIBE_OLLAMA_MODEL", "unit-model")
    monkeypatch.setenv("LINKSCRIBE_OLLAMA_RETAIN_MODELS", "0")
    replies = iter(([2, 6, 11], [2, 3, 6, 10, 13, 14]))
    def respond(endpoint, payload, *, timeout):
        assert endpoint == "/api/chat"
        if m.e.is_ollama_control_request(payload):
            return {"done": True, "done_reason": "unload"}
        assert timeout == 240 and payload["options"]["num_predict"] == 96
        assert payload["think"] is False and payload["model"] == "unit-model"
        assert set(payload["format"]["properties"]) == {"ids"}
        return {"done": True, "done_reason": "stop", "message": {"content": json.dumps({"ids": next(replies)})}}
    monkeypatch.setattr(m.e, "local_ollama_json", respond)
    m.main()
    report = json.loads(path.read_text())
    assert report["semantic_quality"] == "unreviewed"
    assert len(report["events"]) == 3 and report["events"][-1]["response"]["done_reason"] == "unload"
    assert len(report["results"]) == 2 and all(all(r["coverage"].values()) for r in report["results"])
    assert m.e.local_ollama_json is respond
