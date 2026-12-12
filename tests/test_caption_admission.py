"""Caption selection, admission and link-mode regressions (no provider calls)."""
import sys
from types import SimpleNamespace

import pytest
import app as module


class Track:
    def __init__(self, language, cues=(), generated=False, error=None):
        self.language_code = language
        self.is_generated = generated
        self.cues = cues
        self.error = error
        self.calls = 0

    def fetch(self):
        self.calls += 1
        if self.error is not None:
            raise self.error
        return iter(self.cues)


def cue(text="Hello", start=0.0, duration=1.0):
    return SimpleNamespace(text=text, start=start, duration=duration)


def install(monkeypatch, *tracks):
    monkeypatch.setitem(sys.modules, "youtube_transcript_api", SimpleNamespace(
        YouTubeTranscriptApi=lambda: SimpleNamespace(list=lambda identifier: tracks)))


def test_regional_preference_and_unicode(monkeypatch):
    other = Track("fr", [cue("Bonjour")])
    regional = Track("el-GR", [cue("Καλημέρα &amp; καλώς ήρθες")])
    generated = Track("en", [cue("Hello")], generated=True)
    install(monkeypatch, other, regional, generated)
    assert module._captions("example", "auto") == (
        [{"start": 0.0, "end": 1.0, "text": "Καλημέρα & καλώς ήρθες"}], "el-GR")
    assert (other.calls, regional.calls, generated.calls) == (0, 1, 0)


def test_empty_after_unescape_uses_next_same_language(monkeypatch):
    blank = Track("en", [cue("&nbsp;"), cue(" ")])
    french = Track("fr", [cue("Bonjour")])
    regional = Track("en-US", [cue("English")], generated=True)
    install(monkeypatch, blank, french, regional)
    assert module._captions("example", "en")[0][0]["text"] == "English"
    assert (blank.calls, french.calls, regional.calls) == (1, 0, 1)


def test_no_cross_language_fallback(monkeypatch):
    blank = Track("el", [cue("&nbsp;")])
    french = Track("fr", [cue("Bonjour")])
    install(monkeypatch, blank, french)
    with pytest.raises(module.ReadableError, match="empty"):
        module._captions("example", "el")
    assert french.calls == 0


def test_access_failure_never_tries_next_track(monkeypatch):
    denied = Track("en", error=RuntimeError("sign in required"))
    alternate = Track("en", [cue()], generated=True)
    install(monkeypatch, denied, alternate)
    with pytest.raises(RuntimeError, match="sign in required"):
        module._captions("example", "en")
    assert alternate.calls == 0


@pytest.mark.parametrize("bad", [cue(start=float("nan")), cue(duration=float("inf")),
    cue(start=-0.1), cue(duration=-1), cue(start=True), cue(duration=False),
    cue(start="1"), cue(duration="2"), cue(start=10**1000), cue(text="\ud800"),
    cue(text=42), cue(start=7200), cue(start=7199, duration=2), cue(text="x"*25001)])
def test_bad_cue_rejects_entire_track(monkeypatch, bad):
    alternate = Track("en", [cue("Other")], generated=True)
    install(monkeypatch, Track("en", [cue("Healthy"), bad]), alternate)
    with pytest.raises(module.ReadableError):
        module._captions("example", "en")
    assert alternate.calls == 0


def test_exact_backup_count_limit_and_overflow(monkeypatch):
    cues = [cue()] * 30000
    install(monkeypatch, Track("en", cues))
    assert len(module._captions("example", "en")[0]) == 30000
    install(monkeypatch, Track("en", cues + [cue()]))
    with pytest.raises(module.ReadableError, match="size"):
        module._captions("example", "en")


def test_zero_duration_near_end_keeps_valid_native_precision(monkeypatch):
    install(monkeypatch, Track("en", [cue(start=7199.9999, duration=0)]))
    segments, _ = module._captions("example", "en")
    assert segments[0]["start"] == 7199.9999
    assert segments[0]["end"] == 7200


def test_regular_captions_keep_order_overlap_and_minimum_duration(monkeypatch):
    install(monkeypatch, Track("en", [cue("First", 1.0, 1.0), cue("Second", 1.5, 0.0)]))
    assert module._captions("example", "en")[0] == [
        {"start": 1.0, "end": 2.0, "text": "First"},
        {"start": 1.5, "end": 1.6, "text": "Second"}]


@pytest.mark.parametrize("mode", ["smart", "captions"])
def test_invalid_caption_link_mode(monkeypatch, mode):
    install(monkeypatch, Track("en", [cue(start=-1)]))
    calls = []
    monkeypatch.setattr(module, "_set", lambda *a, **k: None)
    monkeypatch.setattr(module, "_download_source_audio", lambda *a: (calls.append("download") or ("audio", "Title")))
    monkeypatch.setattr(module, "_recognize", lambda *a, **k: SimpleNamespace(segments=[{"start":0,"end":1,"text":"Audio"}], language="en"))
    monkeypatch.setattr(module, "_enhance_and_save", lambda *a, **k: calls.append((a[1], a[3])))
    source = SimpleNamespace(provider="youtube", video_id="example")
    if mode == "captions":
        with pytest.raises(module.ReadableError, match="Captions are not available"):
            module._process_link("job", source, mode, "en", "tiny")
        assert calls == []
    else:
        module._process_link("job", source, mode, "en", "tiny")
        assert calls == ["download", ([{"start":0,"end":1,"text":"Audio"}], "local_audio_ai")]
