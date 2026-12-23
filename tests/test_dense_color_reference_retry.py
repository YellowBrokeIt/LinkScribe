"""Captured exact-head color-only failure; corrected replies are synthetic."""
from copy import deepcopy
import json
from pathlib import Path

import pytest
import enhancements as ai
from test_translation_near_copy import install

FIXTURES = Path(__file__).parent / "fixtures"
CAPTURE = json.loads((FIXTURES / "dense_color_retry_2026_12_11.json").read_text(encoding="utf-8"))
CASE = next(c for c in json.loads((FIXTURES / "translation_quality_cases.json").read_text(encoding="utf-8"))["cases"]
            if c["id"] == CAPTURE["case_id"])
SOURCE = CASE["segments"][0]["text"].split("\n\n")[-1]
REFERENCE = CASE["reference_translations"][0].split("\n\n")[-1]
MASKED = SOURCE.replace("LA-27", "[[LSREF_A]]")
CORRECTED = REFERENCE.replace("LA-27", "[[LSREF_A]]")


# Earlier captured replies contain independent recording, charge and speaker-identity
# errors. Use the corresponding reference paragraphs only for later color-retry
# controls. Preserve the raw fixture and separate earliest-failure replays.
REFERENCE_PARAGRAPHS = CASE["reference_translations"][0].split("\n\n")
RECORDING_REPAIRED = [[REFERENCE_PARAGRAPHS[0]]] + CAPTURE["replies"][1:2] + [[REFERENCE_PARAGRAPHS[2]]] + CAPTURE["replies"][3:]
REPLIES = RECORDING_REPAIRED[:5] + [[REFERENCE_PARAGRAPHS[5]]] + RECORDING_REPAIRED[6:]


def test_unmodified_capture_rejected_at_first_recording_error(monkeypatch):
    source = deepcopy(CASE["segments"])
    calls = install(monkeypatch, CAPTURE["replies"])
    with pytest.raises(ai.EnhancementError, match="media recording into a printed copy"):
        ai.translate_segments(source, "el", "en")
    assert len(calls) == 1
    assert source == CASE["segments"]


def test_capture_with_recording_and_charge_repaired_rejects_speaker_error(monkeypatch):
    source = deepcopy(CASE["segments"])
    calls = install(monkeypatch, RECORDING_REPAIRED)
    with pytest.raises(ai.EnhancementError, match="changed a speaker's name"):
        ai.translate_segments(source, "el", "en")
    assert len(calls) == 6
    assert source == CASE["segments"]


def assert_retry(calls):
    assert len(calls) == len(REPLIES)
    assert calls[-1]["messages"][1] == {"role": "user", "content": MASKED}
    assert "όχι JSON" in calls[-1]["messages"][0]["content"]
    assert "yellow box = κίτρινο κουτί" in calls[-1]["messages"][0]["content"]
    assert calls[-1]["response_schema"] == calls[-2]["response_schema"]
    assert len(ai._translation_json([MASKED]).encode()) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES


def test_captured_failed_color_retry_is_not_saved(monkeypatch):
    source = deepcopy(CASE["segments"])
    calls = install(monkeypatch, REPLIES)
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(source, "el", "en")
    assert_retry(calls)
    assert source == CASE["segments"]


@pytest.mark.parametrize("reply,error", [
    (CORRECTED.replace("[[LSREF_A]]", "LA-27"), "protected reference markers"),
    (CORRECTED.replace("[[LSREF_A]]", "x[[LSREF_A]]"), "protected reference markers"),
    (CORRECTED.replace("[[LSREF_A]]", "[[LSREF_A]] [[LSREF_A]]"), "protected reference markers"),
    (CORRECTED + " [[other]]", "protected reference markers"),
    (CORRECTED.replace("16:30", "16:40"), "numeric value"),
    (CORRECTED.replace("κίτρινο", "κόκκινο"), "object color"),
])
def test_retry_preserves_existing_admission(monkeypatch, reply, error):
    source = deepcopy(CASE["segments"])
    calls = install(monkeypatch, REPLIES[:-1] + [[reply]])
    with pytest.raises(ai.EnhancementError, match=error):
        ai.translate_segments(source, "el", "en")
    assert_retry(calls)
    assert source == CASE["segments"]


def test_synthetic_recovery_reassembles_original_paragraphs(monkeypatch):
    source = deepcopy(CASE["segments"])
    calls = install(monkeypatch, REPLIES[:-1] + [[CORRECTED]])
    result = ai.translate_segments(source, "el", "en")
    assert_retry(calls)
    assert source == CASE["segments"]
    assert result[0]["text"].endswith(REFERENCE)
    assert result[0]["text"].count("\n\n") == source[0]["text"].count("\n\n")
    assert {k:v for k,v in result[0].items() if k != "text"} == {k:v for k,v in source[0].items() if k != "text"}
