"""Only admitted native probabilities may establish whole-recording silence."""
import importlib
from types import SimpleNamespace

import numpy as np
import pytest

import app
import asr_coverage_review


@pytest.mark.parametrize("score,expected", [
    (True, None), (False, None), (1.01, None), (-0.01, None),
    (10**1000, None), (-10**1000, None), (float("nan"), None),
    (float("inf"), None), (float("-inf"), None), ("0.99", None),
    (None, None), (0, 0), (0.6, 0.6), (0.1, 0.1),
], ids=["true", "false", "above-one", "below-zero", "huge-positive",
        "huge-negative", "nan", "inf", "negative-inf", "string", "missing",
        "zero", "at-threshold", "low"])
@pytest.mark.parametrize("position", [0, 1])
def test_unknown_or_low_score_preserves_complete_transcript(monkeypatch, score, expected, position):
    audio = np.full(32000, 0.001, dtype=np.float32)
    before = audio.tobytes()
    scores = [0.99, 0.99]
    scores[position] = score
    texts = ["English speech", "Ελληνική ομιλία"]
    cues = [SimpleNamespace(start=i, end=i+1, text=texts[i], no_speech_prob=scores[i])
            for i in range(2)]
    monkeypatch.setattr(app, "_decode_bounded_audio", lambda *a, **k: audio)
    monkeypatch.setattr(app, "_whisper_model", lambda _: SimpleNamespace(
        transcribe=lambda *a, **k: (iter(cues), SimpleNamespace(language="el"))))
    calls = []
    def vad(*a, **k):
        calls.append("vad")
        return []
    monkeypatch.setattr(importlib.import_module("faster_whisper.vad"), "get_speech_timestamps", vad)
    captured = []
    def review(value, segments, *, no_speech_scores):
        assert value is audio
        captured.extend(no_speech_scores)
        return None
    monkeypatch.setattr(asr_coverage_review, "review_warning", review)
    result = app._recognize("owned.wav", "auto", "tiny")
    assert result.segments == [{"start": i, "end": i+1, "text": t} for i,t in enumerate(texts)]
    assert result.language == "el" and audio.tobytes() == before and not calls
    wanted = [0.99, 0.99]
    wanted[position] = expected
    assert captured == wanted


@pytest.mark.parametrize("score", [0.60001, 0.99, 1, 1.0])
@pytest.mark.parametrize("corroborated", [False, True])
def test_valid_high_probabilities_still_require_corroboration(monkeypatch, score, corroborated):
    audio = np.full(16000, 0.001, dtype=np.float32)
    cue = SimpleNamespace(start=0, end=1, text="Recognized phrase", no_speech_prob=score)
    monkeypatch.setattr(app, "_decode_bounded_audio", lambda *a, **k: audio)
    monkeypatch.setattr(app, "_whisper_model", lambda _: SimpleNamespace(
        transcribe=lambda *a, **k: (iter([cue]), SimpleNamespace(language="en"))))
    calls = []
    def vad(value, **options):
        assert value is audio and options == {"sampling_rate": 16000}
        calls.append(True)
        return [{"start": 0, "end": 100}] if corroborated else []
    monkeypatch.setattr(importlib.import_module("faster_whisper.vad"), "get_speech_timestamps", vad)
    if corroborated:
        result = app._recognize("owned.wav", "en", "tiny")
        assert result.segments == [{"start": 0, "end": 1, "text": cue.text}]
    else:
        with pytest.raises(app.ReadableError, match="No spoken words"):
            app._recognize("owned.wav", "en", "tiny")
    assert calls == [True]
