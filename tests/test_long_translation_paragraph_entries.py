"""Long bilingual request framing; reference replies are synthetic controls."""
import json
from copy import deepcopy
from pathlib import Path

import pytest
import enhancements as ai

CASE = next(case for case in json.loads(
    (Path(__file__).parent / 'fixtures/translation_quality_cases.json').read_text(encoding='utf-8'))['cases']
    if case['id'] == 'long-en-el-community-archive')


def test_long_archive_paragraphs_are_independent_entries(monkeypatch):
    source = deepcopy(CASE['segments'])
    before = deepcopy(source)
    originals = source[0]['text'].split('\n\n')
    expected = CASE['reference_translations'][0]
    outputs = dict(zip(originals, expected.split('\n\n')))
    calls = []

    def reply(payload):
        wire = payload['messages'][1]['content'].split('JSON input: ', 1)[1]
        items = json.loads(wire)
        assert len(wire.encode()) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
        calls.append(items)
        return {'translations': [outputs[item['text']] for item in items]}

    monkeypatch.setattr(ai, '_ollama', reply)
    assert ai.translate_segments(source, 'el', 'en') == [{**source[0], 'text': expected}]
    assert source == before
    assert [item['text'] for batch in calls for item in batch] == originals
    assert len(calls) == 4  # same number of ordinary requests as retained parent run


def test_long_paragraph_entries_reject_moved_quantities(monkeypatch):
    paragraphs = ['There were 17 chairs. ' + 'The hall was ready. ' * 14,
                  'There were 42 tables. ' + 'The room was ready. ' * 14,
                  'The building was open. ' * 20]
    source = [{'start': 0, 'end': 10, 'text': '\n\n'.join(paragraphs)}]
    outputs = ['Υπήρχαν 42 καρέκλες. Η αίθουσα ήταν έτοιμη.',
               'Υπήρχαν 17 τραπέζια. Το δωμάτιο ήταν έτοιμο.',
               'Το κτίριο ήταν ανοιχτό.']
    # The old whole-segment numeric check accepts these swapped counts.
    replies = dict(zip((p.strip() for p in paragraphs), outputs))
    calls = []
    def reply(payload):
        wire = payload['messages'][1]['content'].split('JSON input: ', 1)[1]
        calls.append(wire)
        return {'translations': [replies[item['text']] for item in json.loads(wire)]}
    monkeypatch.setattr(ai, '_ollama', reply)
    with pytest.raises(ai.EnhancementError, match='numeric value'):
        ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 1


def test_long_entries_preserve_crlf_and_hard_split_fallback():
    text = '  First paragraph. \r\n \t\r\n\t' + 'Long second paragraph. ' * 100 + '\n\nLast paragraph.  '
    entries = list(ai._bilingual_request_fragments(text, 'en', 'el'))
    assert ''.join(part for part, _ in entries) == text
    assert entries[0][1] and entries[-1][1]
    assert all(not complete for _, complete in entries[1:-1])
    assert all(len(ai._translation_json([part.strip()]).encode()) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
               for part, _ in entries)
    assert list(ai._bilingual_request_fragments(text, None, 'el')) == [
        (part, False) for part in ai._translation_fragments(text, ai.MAX_JSON_TRANSLATION_INPUT_BYTES)]


def test_reference_recovery_rejects_actual_omitted_entry(monkeypatch):
    # The complete retry response retained by da685b4, artifact 16015333381.
    # Replayed under changed framing after synthetic initial replies; not a
    # continuous actual inference run.
    actual = [
        'Πριν κλείσει η συνέντευξη, η Μαρία ανάγνωσε ξανά το πρόγραμμα.',
        'Το πρώτο επιστροφικό έγραψε για 14 Ιουνίου, όχι 4 Ιουνίου. Δύο εθελοντές θα συγκρίναν το αρχικό, το μέσο και το τέλος της κάθε μακρύς συνέντευξης, έτσι ώστε να δεν παραλείψει ένα τελικό παράγραφο που θα δεν παρατηρηθεί.'
    ]
    originals = CASE['segments'][0]['text'].split('\n\n')
    expected = CASE['reference_translations'][0].split('\n\n')
    replies = dict(zip(originals, expected))
    calls = []
    def respond(payload):
        wire = payload['messages'][1]['content'].split('JSON input: ', 1)[1]
        entries = json.loads(wire)
        calls.append(entries)
        if '[[LSREF_A]]' in wire:
            assert len(entries) == 2 and '[[LSREF_A]]' in entries[1]['text']
            return {'translations': actual}
        return {'translations': [replies[entry['text']].replace('LA-27', 'LA-28') for entry in entries]}
    monkeypatch.setattr(ai, '_ollama', respond)
    source = deepcopy(CASE['segments'])
    before = deepcopy(source)
    with pytest.raises(ai.EnhancementError, match='protected reference markers'):
        ai.translate_segments(source, 'el', 'en')
    assert source == before and len(calls) == 5


@pytest.mark.parametrize('outcome', ['translated', 'copied', 'partial', 'number'])
def test_copied_long_paragraph_batch_changes_retry_protocol(monkeypatch, outcome):
    # Exact final two ordinary/retry replies from the 2fba9ca translation
    # artifact 16018284094. Earlier replies use synthetic references; a
    # successful raw response is synthetic, not a new inference result.
    source = deepcopy(CASE['segments'])
    before = deepcopy(source)
    originals = source[0]['text'].split('\n\n')
    expected = CASE['reference_translations'][0].split('\n\n')
    replies = dict(zip(originals, expected))
    copied = [originals[-2].replace('for 14 June', 'for :14 June'), originals[-1]]
    copied_retry = [originals[-2].replace('for 14 June', 'for  14 June'), originals[-1]]
    calls = []

    def reply(payload):
        calls.append(deepcopy(payload))
        wire = payload['messages'][1]['content']
        if len(calls) == 5:
            if outcome == 'copied':
                return {'translations': copied_retry}
            if outcome == 'partial':
                return {'translations': [expected[-2], originals[-1]]}
            if outcome == 'number':
                return {'translations': [expected[-2].replace('14', '15'), expected[-1]]}
            return {'translations': expected[-2:]}
        items = json.loads(wire.split('JSON input: ', 1)[1])
        if len(calls) == 4:
            assert [item['text'] for item in items] == originals[-2:]
            return {'translations': copied}
        return {'translations': [replies[item['text']] for item in items]}

    monkeypatch.setattr(ai, '_ollama', reply)
    if outcome == 'translated':
        assert ai.translate_segments(source, 'el', 'en') == [
            {**source[0], 'text': CASE['reference_translations'][0]}]
    else:
        match = 'original text unchanged|substantially unchanged|source.language prose|numeric value|untranslated'
        with pytest.raises(ai.EnhancementError, match=match):
            ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 5 and source == before
    assert calls[-1]['messages'][1]['content'] == '\n\n'.join(originals[-2:])
    assert 'ακριβώς 2 παραγράφους' in calls[-1]['messages'][0]['content']
    assert calls[-1]['response_schema'] == calls[-2]['response_schema']
