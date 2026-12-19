"""Bound the persisted translation, not just individual model replies."""
import copy

import pytest
import enhancements as ai
import library_backup


def segment(text):
    return {"start": 0.125, "end": 1.875, "text": text, "speaker": "Speaker 1"}


def install_model(monkeypatch, profile, reply):
    monkeypatch.setattr(ai, "translation_backend", lambda: "ollama")
    monkeypatch.setattr(ai, "translation_profile", lambda: profile)
    calls = []

    def respond(payload):
        if payload.get("plain_text"):
            count = 1
        else:
            count = payload["response_schema"]["properties"]["translations"]["minItems"]
        texts = [reply() for _ in range(count)]
        calls.extend(texts)
        return texts[0] if payload.get("plain_text") else {"translations": texts}

    monkeypatch.setattr(ai, "_ollama", respond)
    return calls


@pytest.mark.parametrize("profile", ["json", "translategemma"])
def test_oversized_assembly_stops_further_inference(monkeypatch, profile):
    source = [segment("Source sentence. " * 480)]
    before = copy.deepcopy(source)
    maximum = ai.MAX_JSON_TRANSLATION_INPUT_BYTES if profile == "json" else ai.MAX_TRANSLATION_INPUT_BYTES
    fragments = list(ai._translation_fragments(source[0]["text"], maximum))
    calls = install_model(monkeypatch, profile, lambda: "α" * 8000)
    assert len(fragments) > 4
    with pytest.raises(ai.EnhancementError, match="saved transcript segment limit"):
        ai.translate_segments(source, "el", "en")
    assert len(calls) == 4 < len(fragments)
    assert all(len(text.encode("utf-8")) <= ai.MAX_TRANSLATION_OUTPUT_BYTES for text in calls)
    assert source == before


@pytest.mark.parametrize("profile", ["json", "translategemma"])
def test_exact_character_boundary_includes_restored_whitespace(monkeypatch, profile):
    source = [segment("Source sentence. " * 480)]
    before = copy.deepcopy(source)
    maximum = ai.MAX_JSON_TRANSLATION_INPUT_BYTES if profile == "json" else ai.MAX_TRANSLATION_INPUT_BYTES
    fragments = list(ai._translation_fragments(source[0]["text"], maximum))
    separators = sum(len(fragment) - len(fragment.strip()) for fragment in fragments)
    assert all(fragment.strip() for fragment in fragments)
    count, remainder = divmod(25000 - separators, len(fragments))
    replies = ["α" * (count + (index < remainder)) for index in range(len(fragments))]
    expected = "".join(fragment[:len(fragment) - len(fragment.lstrip())] + reply +
                       fragment[len(fragment.rstrip()):] for fragment, reply in zip(fragments, replies))
    iterator = iter(replies)
    calls = install_model(monkeypatch, profile, lambda: next(iterator))
    result = ai.translate_segments(source, "el", "en")
    assert result == [segment(expected)] and len(expected) == 25000
    assert len(calls) == len(fragments)
    assert len(expected.encode("utf-8")) > ai.MAX_TRANSLATION_OUTPUT_BYTES
    library_backup._validate_timed_enhancements(source, {"el": result}, None)
    assert source == before


@pytest.mark.parametrize("letter", ["a", "α", "😀"])
def test_native_translation_final_boundary_and_release(monkeypatch, letter):
    import marian_translation as marian
    monkeypatch.setattr(ai, "translation_backend", lambda: "marian")
    released = []
    monkeypatch.setattr(marian, "release_model", lambda: released.append(True))
    source = [segment("Original text")]
    monkeypatch.setattr(marian, "translate_segments", lambda *args: [segment(letter * 25000)])
    result = ai.translate_segments(source, "el", "en")
    library_backup._validate_timed_enhancements(source, {"el": result}, None)
    monkeypatch.setattr(marian, "translate_segments", lambda *args: [segment(letter * 25001)])
    with pytest.raises(ai.EnhancementError, match="saved transcript segment limit"):
        ai.translate_segments(source, "el", "en")
    assert released == [True, True] and source == [segment("Original text")]
