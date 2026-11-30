"""Fail closed when the model returns the exact summary instruction as content."""
import pytest

import enhancements


@pytest.mark.parametrize("placeholder", [
    "A concise factual summary of the transcript content in English, at most 8 key points",
    "  A CONCISE FACTUAL SUMMARY OF THE TRANSCRIPT CONTENT IN GREEK,\n at most 8 key points. ",
])
def test_exact_summary_instruction_echo_is_rejected(placeholder):
    with pytest.raises(enhancements.EnhancementError, match="instruction placeholder"):
        enhancements._summary_result(
            {"summary": placeholder, "key_points": ["One point."]}, []
        )


def test_factual_summary_may_quote_the_instruction_words():
    result = enhancements._summary_result(
        {
            "summary": 'The transcript literally contains the phrase "concise factual summary".',
            "key_points": ["The phrase appears as quoted source text."],
        },
        [{"start": 0.0, "title": "Quoted wording"}],
    )
    assert result["summary"].startswith("The transcript literally")
    assert result["chapters"] == [{"start": 0.0, "title": "Quoted wording"}]


def test_normal_factual_summary_is_unchanged():
    expected = {
        "summary": "Maria recorded three videos in Athens.",
        "key_points": ["Maria recorded three videos."],
        "chapters": [{"start": 0.5, "title": "Videos in Athens"}],
    }
    assert enhancements._summary_result(
        {"summary": expected["summary"], "key_points": expected["key_points"]},
        expected["chapters"],
    ) == expected



def test_duplicate_key_points_are_rejected_after_unicode_and_punctuation_normalization():
    with pytest.raises(enhancements.EnhancementError, match="duplicate key points"):
        enhancements._summary_result(
            {
                "summary": "Maria recorded three videos.",
                "key_points": [
                    "Maria recorded three videos.",
                    "  MARIA   RECORDED THREE VIDEOS!  ",
                ],
            },
            [],
        )


def test_distinct_key_points_are_preserved_without_reordering():
    points = ["Maria recorded three videos.", "She saved the transcript as a text file."]
    result = enhancements._summary_result(
        {"summary": "Maria recorded videos and saved the transcript.",
         "key_points": points},
        [{"start": 0.5, "title": "Recording"}],
    )
    assert result["key_points"] == points


@pytest.mark.parametrize("notes", [
    "Summarizing transcript excerpt factually with strict adherence to stated facts. Preserving actors, quantities, negation, permission limits, distinguishing completed actions, plans, and unanswered questions. Ensuring each permission/prohibition is explicit. Avoiding added entities or causal relationships. Prioritizing decisions, constraints, actions over background. Key points are distinct, complete propositions. All ",
    "The task is to summarize a transcript excerpt factually in Greek, following specific constraints. I need to extract key facts from the transcript, preserve actors, quantities, negation, permission limits, distinguish completed actions, plans, and unanswered questions, and write the summary in Greek. The summary must be a concrete fact from the transcript, distinct and complete propositions, not fragments or repeats. ",
])
def test_actual_map_instruction_echo_cannot_reach_final_synthesis(monkeypatch, notes):
    calls = []
    def respond(payload):
        calls.append(payload)
        return {"notes": notes, "chapter_title": "Meeting"}
    monkeypatch.setattr(enhancements, "_ollama", respond)
    source = [{"start": 0, "text": "First source excerpt. " * 150},
              {"start": 10, "text": "Second source excerpt. " * 150}]
    with pytest.raises(enhancements.EnhancementError, match="instruction placeholder"):
        enhancements.summarize_segments(source, "en")
    assert len(calls) == 1
    assert "notes" in calls[0]["response_schema"]["properties"]


def test_factual_note_may_quote_task_words():
    note = 'Maria quoted "summarizing transcript excerpt factually" while explaining quantities and permission limits.'
    assert enhancements._summary_note({"notes": note}, enhancements.MAX_SUMMARY_NOTE_BYTES) == note


def test_intermediate_prompt_names_concrete_schema_fields_not_final_key_points(monkeypatch):
    calls = []
    def respond(payload):
        calls.append(payload)
        if "notes" in payload["response_schema"]["properties"]:
            return {"notes": "Maria approved the booking.", "chapter_title": "Booking"}
        return {"summary": "Maria approved the booking.", "key_points": ["Booking approved."]}
    monkeypatch.setattr(enhancements, "_ollama", respond)
    enhancements.summarize_segments([
        {"start": 0, "text": "First source excerpt. " * 150},
        {"start": 10, "text": "Second source excerpt. " * 150},
    ], "el")
    maps = [c for c in calls if "notes" in c["response_schema"]["properties"]]
    assert len(maps) >= 2
    for call in maps:
        prompt = call["messages"][0]["content"]
        assert "concrete facts" in prompt and "chapter_title" in prompt
        assert "key points" not in prompt
        assert "in Greek" in prompt and "permission limits" in prompt
        assert call["num_predict"] == enhancements.MAX_SUMMARY_INTERMEDIATE_PREDICT
