from types import SimpleNamespace
import pytest
from probe_asr_temperature_followup import ARMS, evaluate, run_arm


class Rejected(Exception):
    pass


@pytest.mark.parametrize("arm", ARMS)
@pytest.mark.parametrize("kind", ["ok", "invalid", "silence", "noise"])
def test_arm_preserves_admission_and_records_native_results(arm, kind):
    audio = object()
    original_decode, original_engine = object(), object()
    app = SimpleNamespace(ReadableError=Rejected, _decode_bounded_audio=original_decode, _whisper_model=original_engine)
    requests, seeds, closed, events = [], [], [], []

    class Engine:
        def transcribe(self, pcm, **options):
            assert pcm is audio
            requests.append(options)
            def generate():
                try:
                    yield {"text": "words", "start": 100 if kind == "invalid" else 0, "end": 101 if kind == "invalid" else 1}
                finally:
                    closed.append(True)
            return generate(), {"language": "en"}

    def recognize(path, language, model):
        pcm = app._decode_bounded_audio(path, sampling_rate=16000)
        if kind == "silence":
            raise Rejected("No spoken words were detected in this recording.")
        segments, info = app._whisper_model(model).transcribe(pcm, language=None, vad_filter=False)
        for segment in segments:
            if segment["start"] >= 5:
                raise Rejected("Invalid timestamp")
        if kind == "noise":
            raise Rejected("No spoken words were detected in this recording.")
        return SimpleNamespace(segments=[segment], language="en")

    app._recognize = recognize
    result = run_arm(app, Engine(), audio, "input", "auto", arm, seeds.append, lambda x: x, lambda x: events.append(x["status"]))
    assert app._decode_bounded_audio is original_decode and app._whisper_model is original_engine
    assert seeds == [1729] and events[0] == "running"
    assert result["status"] == ("accepted" if kind == "ok" else "rejected")
    if kind == "silence":
        assert requests == [] and evaluate(result, "silence", None)["no_speech"]
    else:
        assert requests == [{"language": None, "vad_filter": False, **({"temperature": 0.0} if arm == ARMS[1] else {})}]
        assert closed == [True] and len(result["raw_segments"]) == 1
    if kind == "noise":
        assert evaluate(result, "white_noise", None)["no_speech"]


def test_invalid_timestamp_is_not_a_noise_pass():
    assert not evaluate({"status": "rejected", "error": "Invalid timestamp", "requests": [{}]}, "white_noise", None)["no_speech"]


def test_actual_production_rejects_retained_out_of_bounds_start():
    import app
    import numpy as np
    # Actual final native segment 106 from 2026-12-18 provider-report artifact
    # 17231502012. Only the PCM is synthetic; it has the measured sample count.
    raw = SimpleNamespace(start=735.5400000000001, end=736.74, text=" I'm gonna make it.",
                          no_speech_prob=0.5884386897087097)
    audio = np.ones(11746325, dtype=np.float32)
    class Engine:
        def transcribe(self, actual, **kwargs):
            assert actual is audio
            return iter([raw]), SimpleNamespace(language="en")
    for arm in ARMS:
        result = run_arm(app, Engine(), audio, "input", "auto", arm, lambda _: None,
                         vars, lambda _: None)
        assert result["status"] == "rejected"
        assert "outside this recording" in result["error"]
        assert result["raw_segments"] == [vars(raw)]
