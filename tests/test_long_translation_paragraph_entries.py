"""Long bilingual request framing; reference replies are synthetic controls."""
import json
from copy import deepcopy
from pathlib import Path

import pytest
import enhancements as ai
from test_translation_permission_slot import MARKER, SOURCE_CLAUSE, REFERENCE_CLAUSE, PROJECTED_CLAUSE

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
    assert len(calls) == 8 and all(len(batch) == 1 for batch in calls)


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
    # Exercise historical multi-entry framing with the dense isolation disabled.
    monkeypatch.setattr(ai, "DENSE_TRANSLATION_PARAGRAPH_BYTES", 1000)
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
    # Preserve exact historical multi-entry request and failure assertions.
    monkeypatch.setattr(ai, "DENSE_TRANSLATION_PARAGRAPH_BYTES", 1000)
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


@pytest.mark.parametrize('outcome', ['success', 'split_reply', 'wrong_number', 'moved_number', 'wrong_permission'])
def test_dense_paragraph_retry_isolates_source(monkeypatch, outcome):
    # Actual parent 76233bb, translation artifact 16021256741: the last
    # ordinary request copied both English paragraphs; the raw retry returned
    # two pieces of the FIRST paragraph. Earlier and successful responses
    # below are synthetic references. No new real model execution is implied.
    source = deepcopy(CASE['segments'])
    before = deepcopy(source)
    originals = source[0]['text'].split('\n\n')
    expected = CASE['reference_translations'][0].split('\n\n')
    replies = dict(zip(originals, expected))
    calls = []
    actual_split = [
        'Πριν κλείσει η συνέντευξη, η Μαρία ανάγνωσε ξανά το πρόγραμμα. Η πρώτη ανάλυση ήταν προγραμματισμένη για το 14 Ιουνίου, όχι για το 4 Ιουνίου.',
        'Οι δύο προσωπεύοντες θα συγκρίναν το αρχικό, το μέσο και το τέλος της κάθε μεγάλης συνέντευξης, ώστε να δεν παραλείψει ένα παράγραφο τελικού. Αν η συνοπτική αναφορά είπε ότι η άδεια έχει επιτραπεί όταν έχει μόνο επιτρέπεται, θα το διορθώναν πριν δείξουν το στην Σοφία.'
    ]

    def reply(payload):
        calls.append(deepcopy(payload))
        wire = payload['messages'][1]['content']
        items = json.loads(wire.split('JSON input: ', 1)[1])
        schema = payload['response_schema']['properties']['translations']
        if len(calls) == 8:
            # The permission-aware recovery now frames the copied paragraph
            # in one request. Preserve its exact sentences and numeric roles.
            parts = [part + '.' for part in originals[-2][:-1].split('. ')]
            assert len(parts) == 4
            assert [item['id'] for item in items] == list(range(4))
            assert [item['text'] for item in items] == parts
            assert ' '.join(parts) == originals[-2]
            assert schema['minItems'] == schema['maxItems'] == 4
            assert len(wire.split('JSON input: ', 1)[1].encode()) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
            assert 'είχε δοθεί ενώ είχε μόνο ζητηθεί' in payload['messages'][0]['content']
            if outcome == 'split_reply':
                return {'translations': actual_split}
            translated = [part + '.' for part in expected[-2][:-1].split('. ')]
            assert len(translated) == 4
            if outcome == 'wrong_number':
                translated[1] = translated[1].replace('14', '15')
            if outcome == 'moved_number':
                translated[1] = translated[1].replace('14 Ιουνίου, όχι για τις 4 Ιουνίου', 'τον Ιούνιο')
                translated[2] = translated[2][:-1] + ' στις 14 Ιουνίου, όχι στις 4 Ιουνίου.'
            if outcome == 'wrong_permission':
                translated[-1] = translated[-1].replace('ενώ αυτή είχε απλώς ζητηθεί', 'ότι αυτή είχε απλώς ζητηθεί')
            return {'translations': translated}
        assert schema['minItems'] == schema['maxItems'] == 1
        assert len(items) == 1
        assert len(ai._translation_json([items[0]['text']]).encode()) <= 1000
        text = items[0]['text']
        if len(calls) == 7:
            assert text == originals[-2]
            return {'translations': [text.replace('for 14 June', 'for :14 June')]}
        if text == originals[-1].replace('LA-27', '[[LSREF_A]]'):
            assert len(calls) == 9
            return {'translations': [expected[-1].replace('LA-27', '[[LSREF_A]]')]}
        return {'translations': [replies[text]]}

    monkeypatch.setattr(ai, '_ollama', reply)
    if outcome == 'success':
        assert ai.translate_segments(source, 'el', 'en') == [{**source[0], 'text': CASE['reference_translations'][0]}]
        assert len(calls) == 9
        assert originals[-1].replace('LA-27', '[[LSREF_A]]') in calls[-1]['messages'][1]['content']
    else:
        match = {'split_reply': 'did not return complete sentences',
                 'wrong_number': 'numeric value', 'moved_number': 'numeric value',
                 'wrong_permission': 'permission'}[outcome]
        with pytest.raises(ai.EnhancementError, match=match):
            ai.translate_segments(source, 'el', 'en')
        assert len(calls) == 8
    assert source == before


# Actual 0aa86df translation artifact 16024765591: third dense paragraph
# was returned in English with an appended explicit truncation annotation.
# Other replies below are synthetic references, not fresh model inference.
TRUNCATED_ANNOTATED_COPY = ('The next discussion concerned a receipt showing €12.50 for replacement batteries. '
    'Eleni said that it was not a charge of €125.00 and asked Maria to check the decimal point before entering the amount. '
    'A separate donation was 3000 sats, not ... (truncated)')


@pytest.mark.parametrize('outcome', ['success', 'repeat', 'wrong_number', 'later_wrong_interview', 'later_collapsed'])
def test_annotated_copied_paragraph_uses_existing_raw_retry(monkeypatch, outcome):
    source = deepcopy(CASE['segments'])
    before = deepcopy(source)
    originals = source[0]['text'].split('\n\n')
    expected = CASE['reference_translations'][0].split('\n\n')
    replies = dict(zip(originals, expected))
    calls = []

    def reply(payload):
        calls.append(deepcopy(payload))
        wire = payload['messages'][1]['content']
        if len(calls) == 4:
            assert wire == originals[2]
            assert payload['response_schema']['properties']['translations']['maxItems'] == 1
            if outcome == 'repeat':
                return {'translations': [TRUNCATED_ANNOTATED_COPY]}
            if outcome == 'wrong_number':
                return {'translations': [expected[2].replace('3000', '4000')]}
            return {'translations': [expected[2]]}
        items = json.loads(wire.split('JSON input: ', 1)[1])
        if len(calls) == 5:
            # The raw retry was consumed by the third paragraph. The next
            # publication paragraph now uses four entries in its existing
            # request; assert the full source, order and unchanged budget.
            assert outcome in {'success', 'later_wrong_interview', 'later_collapsed'}
            assert [item['id'] for item in items] == list(range(4))
            assert [item['text'] for item in items] == [part + '.' for part in originals[3][:-1].split('. ')]
            assert payload['response_schema']['properties']['translations']['minItems'] == 4
            assert payload['response_schema']['properties']['translations']['maxItems'] == 4
            assert len(wire.split('JSON input: ', 1)[1].encode('utf-8')) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
            translated = [part + '.' for part in expected[3][:-1].split('. ')]
            if outcome == 'later_wrong_interview':
                translated[-1] = translated[-1].replace('συνέντευξη', 'επιστολή')
            if outcome == 'later_collapsed':
                translated[1] = 'Ονόματα.'
                translated[3] = 'Άδεια.'
            return {'translations': translated}
        if len(calls) == 7:
            # The later local-processing paragraph is now framed too, after
            # the same spent retry. Verify source, order, exact count and budget.
            assert outcome == 'success'
            assert [item['id'] for item in items] == list(range(4))
            assert [item['text'] for item in items] == [part + '.' for part in originals[5][:-1].split('. ')]
            schema = payload['response_schema']['properties']['translations']
            assert schema['minItems'] == schema['maxItems'] == 4
            assert len(wire.split('JSON input: ', 1)[1].encode('utf-8')) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
            assert payload['num_predict'] == 906
            return {'translations': [part + '.' for part in expected[5][:-1].split('. ')]}
        if len(calls) == 8:
            # The permission-status paragraph now also uses one framed request.
            assert outcome == 'success'
            assert [item['id'] for item in items] == list(range(4))
            assert [item['text'].replace(MARKER, SOURCE_CLAUSE) for item in items] == [part + '.' for part in originals[6][:-1].split('. ')]
            assert items[-1]['text'].count(MARKER) == 1 and MARKER in payload['messages'][0]['content']
            schema = payload['response_schema']['properties']['translations']
            assert schema['minItems'] == schema['maxItems'] == 4
            assert len(wire.split('JSON input: ', 1)[1].encode('utf-8')) <= ai.MAX_JSON_TRANSLATION_INPUT_BYTES
            return {'translations': [part.replace(REFERENCE_CLAUSE, MARKER) + '.' for part in expected[6][:-1].split('. ')]}
        assert len(items) == 1
        text = items[0]['text']
        if len(calls) == 3:
            assert text == originals[2]
            return {'translations': [TRUNCATED_ANNOTATED_COPY]}
        if text == originals[-1].replace('LA-27', '[[LSREF_A]]'):
            return {'translations': [expected[-1].replace('LA-27', '[[LSREF_A]]')]}
        return {'translations': [replies[text]]}

    monkeypatch.setattr(ai, '_ollama', reply)
    if outcome == 'success':
        assert ai.translate_segments(source, 'el', 'en') == [{**source[0], 'text': CASE['reference_translations'][0].replace(REFERENCE_CLAUSE, PROJECTED_CLAUSE)}]
        assert len(calls) == 9
    elif outcome in {'later_wrong_interview', 'later_collapsed'}:
        match = 'interview' if outcome == 'later_wrong_interview' else 'collapsed|substantial|incomplete'
        with pytest.raises(ai.EnhancementError, match=match):
            ai.translate_segments(source, 'el', 'en')
        assert len(calls) == 5
    else:
        with pytest.raises(ai.EnhancementError, match='substantially unchanged|numeric value'):
            ai.translate_segments(source, 'el', 'en')
        assert len(calls) == 4
    assert source == before


@pytest.mark.parametrize('suffix,expected', [
    (' ... (truncated)', True),
    ('… (TRUNCATED)', True),
    (' ... (continued)', False),
    (' ... (truncated) additional words', False),
])
def test_annotated_copy_detector_only_ignores_terminal_truncation_marker(suffix, expected):
    original = CASE['segments'][0]['text'].split('\n\n')[2]
    prefix = TRUNCATED_ANNOTATED_COPY.removesuffix(' ... (truncated)')
    assert ai._near_copied_translation(original, prefix + suffix, 'en', 'el') is expected
    assert not ai._near_copied_translation(original + ' ... (truncated)', prefix + suffix, 'en', 'el')
    assert not ai._near_copied_translation(original, CASE['reference_translations'][0].split('\n\n')[2], 'en', 'el')
