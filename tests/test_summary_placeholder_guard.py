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
