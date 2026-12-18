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


def test_production_worker_and_live_observer_recover_same_media(monkeypatch, tmp_path):
    """Real worker, observer, SQLite and exports; controlled native/provider boundaries."""
    from dataclasses import dataclass
    from types import SimpleNamespace
    import json
    import sys
    import zipfile
    import numpy as np
    import app
    import library
    import smoke_real_links as smoke
    import uvicorn

    @dataclass
    class Segment:
        start: float
        end: float
        text: str
        no_speech_prob: float = 0.1

    @dataclass
    class Info:
        duration: float = 4.0
        duration_after_vad: float = 4.0
        vad_options: object = None
        language: str = "en"
        transcription_options: object = None

    calls, acquisitions = [], []
    def decode(path, sampling_rate=16000):
        assert sampling_rate == 16000
        return np.ones(64000, dtype=np.float32)

    class Model:
        def transcribe(self, audio, language=None, beam_size=5, vad_filter=False,
                       no_speech_threshold=0.6, condition_on_previous_text=False,
                       word_timestamps=False, clip_timestamps="0"):
            calls.append(beam_size)
            def generate():
                if len(calls) == 1:
                    yield Segment(0, 1, "Rejected prefix")
                    yield Segment(4, 5, "Invalid interval")
                else:
                    yield Segment(0, 1, "Recovered transcript")
            return generate(), Info(transcription_options={"beam_size": beam_size})

    class Media:
        duration = 4000000
        streams = SimpleNamespace(audio=[object()])
        def __enter__(self): return self
        def __exit__(self, *args): pass

    def download(job_id, source):
        acquisitions.append(source.url)
        path = app.jobs[job_id].workdir / "audio.wav"
        path.write_bytes(b"controlled media")
        return path, "Owned fixture"

    def fallback(*args, **kwargs):
        pytest.fail("Unexpected fallback decode")

    monkeypatch.setattr(app, "_decode_bounded_audio", decode)
    monkeypatch.setattr(app, "_whisper_model", lambda _: Model())
    monkeypatch.setattr(app, "_download_source_audio", download)
    for name in ("_recognize", "_guarded_worker", "DATA_DIR"):
        monkeypatch.setattr(app, name, getattr(app, name))
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    monkeypatch.setattr(library, "DB_FILE", library.DB_FILE)
    monkeypatch.setenv("LINKSCRIBE_DEVICE", "cpu")
    monkeypatch.setitem(sys.modules, "av", SimpleNamespace(open=lambda _: Media(), time_base=1000000))
    monkeypatch.setitem(sys.modules, "onnxruntime", SimpleNamespace(disable_telemetry_events=lambda: None))
    monkeypatch.setitem(sys.modules, "faster_whisper.vad", SimpleNamespace())
    monkeypatch.setitem(sys.modules, "faster_whisper.audio", SimpleNamespace(decode_audio=fallback))
    monkeypatch.setitem(sys.modules, "faster_whisper.transcribe", SimpleNamespace(decode_audio=fallback, WhisperModel=Model, Segment=Segment))
    for name in ("observe_speech_selection", "observe_whole_recording_speech", "observe_model_resolution"):
        monkeypatch.setattr(smoke, name, lambda *args: None)
    monkeypatch.setattr(uvicorn, "run", lambda *args, **kwargs: None)
    events_path = tmp_path / "events.jsonl"
    smoke.serve(tmp_path, events_path)
    source = app.parse_source("https://vimeo.com/123456789")
    job = app._new_job(source.url)
    app._guarded_worker(job.id, app._process_link, source, "audio", "auto", "small")
    assert job.status == "done" and calls == [5, 5] and acquisitions == [source.url]
    assert not (job.workdir / "audio.wav").exists()
    record = library.get(job.id)
    events = [json.loads(line) for line in events_path.read_text().splitlines()]
    evidence = saved_recognition_evidence([e for e in events if e.get("job_id") == job.id], record)
    assert evidence["recognition_recovered"] is True
    assert expected_saved_segments(evidence["raw_segment_constructions"], 4) == record["segments"]
    assert [s["text"] for s in evidence["rejected_first_attempt"]["raw_segment_constructions"]] == ["Rejected prefix", "Invalid interval"]
    with zipfile.ZipFile(job.workdir / "transcript.zip") as archive:
        assert archive.read("transcript.txt") == b"Recovered transcript\n"
        assert json.loads(archive.read("transcript.json"))["processing_metadata"] == record["processing_metadata"]
