"""Admission checks for model output, with no model downloads or network."""
import sys
from types import SimpleNamespace

import pytest
import app as module


class Audio:
    def __len__(self):
        return 32000

    def any(self):
        return True


def segment(text="Καλημέρα", start=0.0, end=1.0):
    return SimpleNamespace(text=text, start=start, end=end, no_speech_prob=0.0)


def install(monkeypatch, segments, language="el"):
    audio = SimpleNamespace(decode_audio=lambda *a, **k: Audio())
    monkeypatch.setitem(sys.modules, "faster_whisper", SimpleNamespace(audio=audio))
    monkeypatch.setitem(sys.modules, "faster_whisper.audio", audio)
    engine = SimpleNamespace(transcribe=lambda *a, **k: (iter(segments), SimpleNamespace(language=language)))
    monkeypatch.setattr(module, "_whisper_model", lambda *a: engine)


@pytest.mark.parametrize("bad", ["\ud800", "x"*25001, b"bytes", 42, None])
def test_invalid_text_rejects_complete_result(monkeypatch, bad):
    install(monkeypatch, [segment("Valid"), segment(bad)])
    with pytest.raises(module.ReadableError, match="invalid text|transcript size"):
        module._recognize("unused", "auto", "tiny")


def test_count_boundary_and_overflow(monkeypatch):
    cues = [segment()] * 30000
    install(monkeypatch, cues)
    assert len(module._recognize("unused", "auto", "tiny").segments) == 30000
    install(monkeypatch, cues + [segment()])
    with pytest.raises(module.ReadableError, match="transcript size"):
        module._recognize("unused", "auto", "tiny")


def test_preserve_text_and_native_precision(monkeypatch):
    install(monkeypatch, [segment(" "), segment("  " + "α"*25000 + " ", 1.9999, 2.01)])
    result = module._recognize("unused", "auto", "tiny")
    assert result.segments == [{"start": 1.9999, "end": 2.0, "text": "α"*25000}]
    assert result.language == "el"


@pytest.mark.parametrize("bad", ["\ud800", "x"*33, 42, b"el"])
def test_invalid_language(monkeypatch, bad):
    install(monkeypatch, [segment()], language=bad)
    with pytest.raises(module.ReadableError, match="invalid language"):
        module._recognize("unused", "auto", "tiny")


@pytest.mark.parametrize("missing", [None, ""])
def test_language_fallback(monkeypatch, missing):
    install(monkeypatch, [segment()], language=missing)
    assert module._recognize("unused", "en", "tiny").language == "en"


def test_timestamp_conversion_overflow(monkeypatch):
    install(monkeypatch, [segment(start=10**1000)])
    with pytest.raises(module.ReadableError, match="invalid timestamps"):
        module._recognize("unused", "auto", "tiny")
