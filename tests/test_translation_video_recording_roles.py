"""Keep video recording distinct from speech transcription in bilingual output."""
from copy import deepcopy

import pytest

import enhancements as ai


def test_english_video_recording_gets_conditional_greek_guidance(monkeypatch):
    source = [
        {"start": 0, "end": 4, "text": "Maria recorded 3 short videos in Athens."},
        {"start": 4, "end": 8, "text": "The videos explain how to save and translate a transcript."},
    ]
    replies = [
        "Η Μαρία βιντεοσκόπησε 3 σύντομα βίντεο στην Αθήνα.",
        "Τα βίντεο εξηγούν πώς να αποθηκεύσετε και να μεταφράσετε ένα απομαγνητοφωνημένο κείμενο.",
    ]
    calls = []

    def respond(payload):
        calls.append(deepcopy(payload))
        return {"translations": list(replies)}

    monkeypatch.delenv("LINKSCRIBE_TRANSLATION_BACKEND", raising=False)
    monkeypatch.setattr(ai, "_ollama", respond)
    result = ai.translate_segments(source, "el", "en")
    system = calls[0]["messages"][0]["content"]
    assert "Video-recording terminology" in system
    assert "Do not render video recording as audio transcription" in system
    assert "Audio-transcription terminology" in system
    assert result[0]["text"] == replies[0]


def test_greek_video_recording_gets_conditional_english_guidance(monkeypatch):
    source = [{"start": 0, "end": 4, "text": "Ο Νίκος βιντεοσκόπησε 2 σύντομα βίντεο."}]
    calls = []

    def respond(payload):
        calls.append(deepcopy(payload))
        return {"translations": ["Nikos filmed 2 short videos."]}

    monkeypatch.delenv("LINKSCRIBE_TRANSLATION_BACKEND", raising=False)
    monkeypatch.setattr(ai, "_ollama", respond)
    result = ai.translate_segments(source, "en", "el")
    assert "Video-recording terminology" in calls[0]["messages"][0]["content"]
    assert result[0]["text"] == "Nikos filmed 2 short videos."


def test_video_without_recording_action_does_not_get_video_guidance(monkeypatch):
    source = [{"start": 0, "end": 4, "text": "The video explains how to save a transcript."}]
    calls = []

    def respond(payload):
        calls.append(deepcopy(payload))
        return {"translations": ["Το βίντεο εξηγεί πώς να αποθηκεύσετε ένα απομαγνητοφωνημένο κείμενο."]}

    monkeypatch.delenv("LINKSCRIBE_TRANSLATION_BACKEND", raising=False)
    monkeypatch.setattr(ai, "_ollama", respond)
    ai.translate_segments(source, "el", "en")
    assert "Video-recording terminology" not in calls[0]["messages"][0]["content"]


@pytest.mark.parametrize(
    "source,target,source_language,target_language",
    [
        (
            "Maria recorded 3 short videos in Athens.",
            "Maria απομαγνητοφώνησε 3 σύντομα βίντεο στην Αθήνα.",
            "en", "el",
        ),
        (
            "Ο Νίκος βιντεοσκόπησε 2 σύντομα βίντεο.",
            "Nikos transcribed 2 short videos.",
            "el", "en",
        ),
    ],
)
def test_video_recording_must_not_become_transcription(source, target, source_language, target_language):
    before = [{"start": 0, "end": 5, "text": source}]
    after = [{"start": 0, "end": 5, "text": target}]
    with pytest.raises(ai.EnhancementError, match="video-recording action into transcription"):
        ai._translation_result(before, after, source_language, target_language)


def test_explicit_transcription_in_source_remains_allowed():
    source = [{"start": 0, "end": 5, "text": "Maria recorded a video and transcribed its narration."}]
    target = [{"start": 0, "end": 5,
               "text": "Η Μαρία βιντεοσκόπησε ένα βίντεο και απομαγνητοφώνησε την αφήγηση."}]
    assert ai._translation_result(source, target, "en", "el") == target


def test_audio_transcription_without_video_recording_remains_allowed():
    source = [{"start": 0, "end": 5, "text": "The recording was transcribed yesterday."}]
    target = [{"start": 0, "end": 5, "text": "Η ηχογράφηση απομαγνητοφωνήθηκε χθες."}]
    assert ai._translation_result(source, target, "en", "el") == target
