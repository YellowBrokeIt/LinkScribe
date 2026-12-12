"""Keep the live QA instrumentation on the actual production decode path."""
import json
import sys
from types import SimpleNamespace

import numpy as np
import pytest

import app
import library
import smoke_real_links as smoke
import uvicorn


@pytest.mark.parametrize("kind", ["silence", "speech", "error"])
def test_live_server_observes_bounded_decoder(monkeypatch, tmp_path, kind):
    # Exercise the real serve() wiring and production _recognize, replacing
    # only the native frontend/model (no provider or model downloads).
    audio = np.zeros(16000, dtype=np.float32)
    if kind == "speech":
        audio[-1] = 0.125
    calls = []
    failure = ValueError("Owned decoder failure")

    def decode(path, sampling_rate=16000):
        calls.append((path, sampling_rate))
        if kind == "error":
            raise failure
        return audio

    def fallback(*args, **kwargs):
        pytest.fail("Normal recognition unexpectedly invoked a fallback decode")

    from dataclasses import dataclass

    @dataclass
    class Info:
        duration: float = 1.0
        duration_after_vad: float = 1.0
        vad_options: object = None
        language: str = "en"

    decoded = audio

    class Model:
        def transcribe(self, audio, language=None, beam_size=5, vad_filter=False,
                       no_speech_threshold=0.6, condition_on_previous_text=False,
                       word_timestamps=False, clip_timestamps="0"):
            assert kind == "speech" and audio is decoded
            return iter([SimpleNamespace(start=0, end=1, text="Owned speech", no_speech_prob=0)]), Info()

    monkeypatch.setattr(app, "_decode_bounded_audio", decode)
    monkeypatch.setattr(app, "_whisper_model", lambda _: Model() if kind == "speech" else pytest.fail("Unexpected model load"))
    for name in ("_recognize", "_download_source_audio", "_guarded_worker", "DATA_DIR"):
        monkeypatch.setattr(app, name, getattr(app, name))
    monkeypatch.setattr(library, "DB_FILE", library.DB_FILE)
    monkeypatch.setenv("LINKSCRIBE_DEVICE", "cpu")
    for name in ("av", "faster_whisper.vad"):
        monkeypatch.setitem(sys.modules, name, SimpleNamespace())
    monkeypatch.setitem(sys.modules, "onnxruntime", SimpleNamespace(disable_telemetry_events=lambda: None))
    monkeypatch.setitem(sys.modules, "faster_whisper.audio", SimpleNamespace(decode_audio=fallback))
    monkeypatch.setitem(sys.modules, "faster_whisper.transcribe", SimpleNamespace(decode_audio=fallback, WhisperModel=Model))
    # These separate native observers are covered by their own tests. The
    # decoder and transcribe observers are intentionally NOT replaced here.
    for name in ("observe_speech_selection", "observe_segment_creation", "observe_whole_recording_speech", "observe_model_resolution"):
        monkeypatch.setattr(smoke, name, lambda *args: None)
    monkeypatch.setattr(uvicorn, "run", lambda *args, **kwargs: None)
    events_path = tmp_path / "events.jsonl"
    smoke.serve(tmp_path, events_path)
    path = tmp_path / "jobs" / "owned-job" / "audio.wav"
    path.parent.mkdir()
    path.write_bytes(b"Owned fixture")
    if kind == "speech":
        assert app._recognize(path, "auto", "small").segments[0]["text"] == "Owned speech"
    else:
        with pytest.raises(app.ReadableError) as caught:
            app._recognize(path, "auto", "small")
        if kind == "error":
            assert caught.value.__cause__ is failure
        else:
            assert "No spoken words" in str(caught.value)
    assert calls == [(str(path), 16000)]
    events = [json.loads(line) for line in events_path.read_text().splitlines()]
    events = [event for event in events if event.get("job_id") == "owned-job"]
    if kind == "speech":
        evidence = smoke.transcription_evidence(events)
        assert evidence["same_decoded_array_passed_to_asr"] is True
        assert evidence["decoded_array"] == smoke.array_evidence(audio)
    elif kind == "silence":
        evidence = smoke.nonspeech_evidence(events, "silence")
        assert evidence["inference_attempted"] is False
    else:
        assert [event["kind"] for event in events] == ["recognition_start", "recognition_failed"]
