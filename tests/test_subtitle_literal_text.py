"""Subtitle syntax must not reinterpret saved or translated text as markup."""
import pytest

import app


@pytest.mark.parametrize("speaker,text,expected", [
    ("Αλίκη", "x < y & y > z", "Αλίκη: x &lt; y &amp; y &gt; z"),
    ("", "Literal <b>λέξη</b> &amp;", "Literal &lt;b&gt;λέξη&lt;/b&gt; &amp;amp;"),
    ("Speaker <1>", "A --> B", "Speaker &lt;1&gt;: A --&gt; B"),
])
def test_vtt_payload_escapes_literal_markup(speaker, text, expected):
    segment = {"start": 0.0001, "end": 1.9999, "text": text, "speaker": speaker}
    assert app._render_subtitles([segment], "vtt") == (
        "WEBVTT\n\n00:00:00.001 --> 00:00:01.999\n" + expected + "\n")
    assert segment["text"] == text and segment["speaker"] == speaker


@pytest.mark.parametrize("fmt", ["vtt", "srt"])
def test_multiline_speaker_cannot_split_a_cue(fmt):
    segments = [{"start": 0, "end": 1, "text": "Καλημέρα", "speaker": "Α\r\n\nΒ"},
                {"start": 2, "end": 3, "text": "Next"}]
    expected = "Α   Β: Καλημέρα\n\n"
    assert expected in app._render_subtitles(segments, fmt)
    assert segments[0]["speaker"] == "Α\r\n\nΒ"


def test_srt_literal_text_and_existing_timing_policy_unchanged():
    segment = {"start": 0.0001, "end": 1.9999, "text": "x < y & z"}
    assert app._render_subtitles([segment], "srt") == "1\n00:00:00,001 --> 00:00:01,999\nx < y & z\n"
