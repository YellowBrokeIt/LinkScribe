"""Verify summary QA compares the actual timestamped, speaker-labelled prompts."""
from pathlib import Path
import json
import sys

sys.path.insert(0, str(Path(__file__).parent))
import evaluate_summary_quality as evaluator


def _request(content):
    return [{"phase": "direct", "request": {"messages": [
        {"role": "system", "content": "Summary instructions."},
        {"role": "user", "content": content},
    ]}}]


def test_expected_source_request_includes_json_encoded_speaker_annotation():
    label = 'Speaker "A"\nSecond line'
    group = [{"start": 0.5, "text": "First source sentence.", "speaker": label}]

    expected = '[0.5s] [speaker=' + json.dumps(label, ensure_ascii=False) + '] First source sentence.'
    assert evaluator.expected_source_request(group) == expected


def test_source_coverage_accepts_exact_split_text_with_repeated_speaker_prefixes():
    case = {"segments": [{"start": 0.5, "text": "First half, second half.", "speaker": "Speaker 2"},
                         {"start": 30.5, "text": "An unlabelled sentence."}]}
    chunks = [[
        {"start": 0.5, "text": "First half, ", "source_index": 0, "speaker": "Speaker 2"},
        {"start": 0.5, "text": "second half.", "source_index": 0, "speaker": "Speaker 2"},
        {"start": 30.5, "text": "An unlabelled sentence.", "source_index": 1},
    ]]
    actual = evaluator.expected_source_request(chunks[0])

    assert evaluator.source_coverage(case, chunks)
    assert evaluator.source_requests_preserve_source(case, chunks, _request(actual))


def test_source_coverage_rejects_missing_characters_even_when_speaker_label_matches():
    case = {"segments": [{"start": 0.5, "text": "First half, second half.", "speaker": "Speaker 2"}]}
    chunks = [[{"start": 0.5, "text": "First half, second half", "source_index": 0,
                "speaker": "Speaker 2"}]]
    actual = evaluator.expected_source_request(chunks[0])

    assert not evaluator.source_coverage(case, chunks)
    assert not evaluator.source_requests_preserve_source(case, chunks, _request(actual))


def test_source_coverage_rejects_dropped_speaker_annotation():
    case = {"segments": [{"start": 0.5, "text": "First sentence.", "speaker": "Speaker 2"}]}
    chunks = [[{"start": 0.5, "text": "First sentence.", "source_index": 0, "speaker": "Speaker 2"}]]
    actual_without_speaker = "[0.5s] First sentence."

    assert not evaluator.source_requests_preserve_source(case, chunks, _request(actual_without_speaker))


def test_unlabelled_source_request_keeps_the_existing_timestamp_format():
    group = [{"start": 2.0, "text": "No speaker annotation."},
             {"start": 3.25, "text": "Empty speaker.", "speaker": "  "}]
    assert evaluator.expected_source_request(group) == (
        "[2.0s] No speaker annotation.\n[3.2s] Empty speaker."
    )
