"""Caption text is already decoded by the supported youtube-transcript-api parser."""
from html import escape
from types import SimpleNamespace

import pytest
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._transcripts import _TranscriptParser

import app


@pytest.mark.parametrize("language,literal", [
    ("en", "The literal entity is &amp;."),
    ("en", "Type &lt;tag&gt; in the example."),
    ("en", "Use &#65; and &#x42; as written."),
    ("en", "Fish & chips"),
    ("en", "Copyright © and a non-breaking\u00a0space"),
    ("el", "Γράψε &copy; και &notin; όπως είναι."),
    ("el", "Παράδειγμα &#x3B1; και &amp;."),
    ("el", "Αθήνα και Θεσσαλονίκη"),
    ("en", "&nbsp;"),
    ("el", "&Tab;"),
])
def test_preserve_decoded_caption_text(monkeypatch, language, literal):
    # The wire format escapes the caption's HTML representation for XML.
    xml = ('<transcript><text start="1.25" dur="2.5">'
           + escape(escape(literal)) + '</text></transcript>')
    cues = _TranscriptParser().parse(xml)
    assert cues[0].text == literal
    track = SimpleNamespace(language_code=language, is_generated=False, fetch=lambda: cues)
    monkeypatch.setattr(YouTubeTranscriptApi, "list", lambda self, video_id: [track])
    assert app._captions("abcdefghijk", language) == (
        [{"start": 1.25, "end": 3.75, "text": literal}], language)


@pytest.mark.parametrize("text", [None, 42, "\ud800"])
def test_invalid_caption_text_still_rejected(monkeypatch, text):
    cue = SimpleNamespace(text=text, start=1.25, duration=2.5)
    track = SimpleNamespace(language_code="en", is_generated=False, fetch=lambda: [cue])
    monkeypatch.setattr(YouTubeTranscriptApi, "list", lambda self, video_id: [track])
    with pytest.raises(app.ReadableError, match="invalid text"):
        app._captions("abcdefghijk", "en")
