"""Actual joint reply replay and synthetic boundary admission controls."""
from copy import deepcopy
import hashlib
import json
import pytest
import probe_marian_context_pair as p
import probe_marian_temporal_alignment as align

# Actual SHA-verified artifact 16634113125, ordinary joint native reply.
ACTUAL = "I didn't say Anna sold all the books, I said she didn't sell any yesterday, today she can sell one, but that hasn't been decided."


def test_actual_joint_reply_preserves_both_source_segments():
    raw = (p.ROOT / 'docs/marian-context-pair-2026-12-12/actual-native-report.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == 'b5e943df2439947a6f55829169e20902b3924f8775bcff701895c3d58779c2c7'
    native = json.loads(raw)
    source = p.fixture()['segments']
    assert native['source'] == source and native['runtime']['model_sha256'] == p.MODEL_SHA
    assert native['complete'] and not native['structural_pass']
    assert native['trials'][0]['raw_output'] == ACTUAL and not native['trials'][0]['forced']
    before = deepcopy(source)
    result = align.temporal_pair(source, native['trials'][0]['raw_output'])
    assert result == [
        {**source[0], 'text': "I didn't say Anna sold all the books, I said she didn't sell any yesterday."},
        {**source[1], 'text': "Today she can sell one, but that hasn't been decided."}]
    assert source == before
    assert ' '.join(x['text'] for x in result).replace('yesterday. Today', 'yesterday, today') == ACTUAL


def test_synthetic_distinct_days_and_existing_sentence_boundary():
    source = [{'start': 0, 'end': 1, 'speaker': 'Speaker 1', 'text': 'Πήγαμε σήμερα.'},
              {'start': 1, 'end': 2, 'speaker': 'Speaker 1', 'text': 'Αύριο θα επιστρέψουμε.'}]
    result = align.temporal_pair(source, 'We went today. Tomorrow we will return.')
    assert result == [{**source[0], 'text': 'We went today.'},
                      {**source[1], 'text': 'Tomorrow we will return.'}]


@pytest.mark.parametrize('bad', [
    ACTUAL.replace('yesterday, today', 'yesterday today'),
    ACTUAL.replace('yesterday, today', 'yesterday; yesterday, today'),
    ACTUAL.replace('yesterday, today', 'today, yesterday'),
    ACTUAL.replace('yesterday, today', 'yesterday, tomorrow'),
    ACTUAL.replace('yesterday, today', 'yesterday, and today'),
    ACTUAL.replace('yesterday, today', 'yesterday, today today'),
    ACTUAL.replace('yesterday, today', 'yesterday,\ntoday'),
    '"'+ACTUAL+'"',
    ACTUAL[:-1],
    'Yesterday, today.',
])
def test_rejects_ambiguous_or_incomplete_joint_output(bad):
    with pytest.raises(ValueError, match='temporal boundary'):
        align.temporal_pair(p.fixture()['segments'], bad)


@pytest.mark.parametrize('bad', ['repeated', 'same', 'gap', 'speaker', 'quote', 'different_end', 'different_start'])
def test_rejects_ambiguous_source(bad):
    source = p.fixture()['segments']
    if bad == 'repeated': source[0]['text'] = 'Χθες έγινε κάτι. '+source[0]['text']
    elif bad == 'same': source[1]['text'] = source[1]['text'].replace('Σήμερα', 'Χθες')
    elif bad == 'gap': source[1]['start'] += 2
    elif bad == 'speaker': source[1]['speaker'] = 'Speaker 4'
    elif bad == 'quote': source[0]['text'] = '«'+source[0]['text']+'».'
    elif bad == 'different_end': source[0]['text'] = source[0]['text'].replace('χθες.', 'χθες το βράδυ.')
    elif bad == 'different_start': source[1]['text'] = 'Ίσως '+source[1]['text']
    with pytest.raises(ValueError):
        align.temporal_pair(source, ACTUAL)


def test_preserves_original_edge_whitespace():
    source = p.fixture()['segments']
    source[0]['text'] = '  '+source[0]['text']+'  '
    source[1]['text'] = ' '+source[1]['text']+' '
    result = align.temporal_pair(source, ACTUAL)
    assert result[0]['text'].startswith('  I') and result[0]['text'].endswith('.  ')
    assert result[1]['text'].startswith(' Today') and result[1]['text'].endswith('. ')
