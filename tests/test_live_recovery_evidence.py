"""Synthetic observer records: no claim of fresh native inference."""
from copy import deepcopy
import pytest
from smoke_real_links import saved_recognition_evidence, expected_saved_segments


def fixture():
    pcm = {"shape": [64000], "sample_count": 64000, "pcm_sha256": "owned"}
    raw_good = {"start": 0, "end": 1, "text": "Valid second pass"}
    def attempt(raw, terminal, identity):
        array = {**pcm, "array_identity": identity}
        return [
            {"kind": "recognition_start", "audio_sha256": "media", "model": "small", "requested_language": "auto"},
            {"kind": "audio_decoded", "decoded_duration_seconds": 4, "sampling_rate_hz": 16000,
             "decoded_arrays": [array.copy()], "channel_sample_counts": [64000]},
            {"kind": "transcribe_request", "audio_array": array.copy(), "explicit_kwargs": {"vad_filter": False},
             "resolved_options": {"clip_timestamps": "0", "vad_filter": False}},
            {"kind": "transcribe_info", "info": {"duration": 4, "duration_after_vad": 4, "vad_options": None,
                                                  "transcription_options": {"beam_size": 5}}},
            {"kind": "asr_segment_created", "segment": raw}, terminal]
    events = [{"kind": "acquisition_done"}] + attempt(
        {"start": 4, "end": 5, "text": "Invalid"},
        {"kind": "recognition_failed", "errors": [{"type": "ASRStartOutsideRecording"}]}, "first") + attempt(
        raw_good, {"kind": "recognition_done", "segment_count": 1}, "second")
    record = {"segments": [raw_good.copy()], "processing_metadata": {
        "asr": {"timestamp_retry": True}, "warnings": ["Speech recognition was retried once."]}}
    return events, record


def test_recovery_keeps_rejected_attempt_and_valid_projection():
    events, record = fixture()
    result = saved_recognition_evidence(events, record)
    assert result["recognition_recovered"] is True
    assert expected_saved_segments(result["raw_segment_constructions"], 4) == record["segments"]
    with pytest.raises(AssertionError):
        expected_saved_segments(result["rejected_first_attempt"]["raw_segment_constructions"], 4)


@pytest.mark.parametrize("defect", ["missing_warning", "missing_flag", "different_pcm", "different_media", "different_settings", "extra_acquisition", "wrong_error", "no_eof", "extra_attempt", "wrong_count", "different_resolved", "different_effective"])
def test_recovery_rejects_incomplete_or_conflicting_evidence(defect):
    events, record = fixture()
    if defect == "missing_warning": record["processing_metadata"]["warnings"] = []
    if defect == "missing_flag": record["processing_metadata"]["asr"] = {}
    if defect == "different_pcm":
        events[8]["decoded_arrays"][0]["pcm_sha256"] = events[9]["audio_array"]["pcm_sha256"] = "different"
    if defect == "different_media": events[7]["audio_sha256"] = "different"
    if defect == "different_settings": events[9]["explicit_kwargs"]["beam_size"] = 1
    if defect == "different_resolved": events[9]["resolved_options"]["temperature"] = 0
    if defect == "different_effective": events[10]["info"]["transcription_options"]["beam_size"] = 1
    if defect == "extra_acquisition": events.append({"kind": "acquisition_done"})
    if defect == "wrong_error": events[6]["errors"][0]["type"] = "ReadableError"
    if defect == "no_eof": events[5]["segment"]["start"] = 2
    if defect == "extra_attempt": events.extend(deepcopy(events[7:]))
    if defect == "wrong_count": events[-1]["segment_count"] = 2
    with pytest.raises(AssertionError):
        saved_recognition_evidence(events, record)


def test_single_pass_still_uses_original_evidence_contract():
    events, record = fixture()
    record["processing_metadata"] = {}
    result = saved_recognition_evidence(events[:1] + events[7:], record)
    assert result["recognition_recovered"] is False
    assert expected_saved_segments(result["raw_segment_constructions"], 4) == record["segments"]
