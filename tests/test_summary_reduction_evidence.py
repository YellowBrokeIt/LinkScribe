"""Exercise bounded note retention and avoid unnecessary inference.

The captions excerpt comes from actual QA artifact 16031230464. The
ordinary-reducer replies are synthetic; this is not fresh model QA.
"""
from copy import deepcopy

import pytest
import enhancements as e
from test_greek_summary_length_recovery import evaluator, result, run_summary

CAPTION = ('[speaker="Speaker 1"] Στις λεζάντες θα περιγραφόταν ό,τι μπορούσε να '
           'υποστηριχθεί από την εικόνα και τα συνοδευτικά στοιχεία.')


def note(marker, size):
    return marker + '🙂' * ((size - len(marker) - 1) // 4) + '.'


@pytest.mark.parametrize('mode', ['fit', 'growth', 'same_size'])
def test_reduction_retains_unchanged_evidence(monkeypatch, mode):
    if mode == 'fit':
        notes = [note('ONE', 1300), note('TWO', 1300), note('THREE', 1300), CAPTION]
        expected = ['ONE TWO.', notes[2], CAPTION]
    else:
        notes = [note('ONE', 1600), note('TWO', 1600), CAPTION]
        expected = [notes[0], 'TWO. ' + CAPTION]
    segments = [{'start': i * 10, 'text': f'SOURCE_{i} ' + 'x' * 2100} for i in range(len(notes))]
    case = {'segments': segments, 'source_language': 'el'}
    chunks = e._summary_source_chunks(segments, source_language='el')
    assert len(chunks) == len(notes)
    groups = e._summary_note_groups(notes)
    assert len(groups) == 2
    before = deepcopy(segments)
    calls, events = [], []
    map_index = 0
    changed = note('BAD', 1604 if mode == 'growth' else 1600)

    def respond(phase, req):
        nonlocal map_index
        text = req['messages'][-1]['content']
        if phase == 'map':
            value = notes[map_index]
            map_index += 1
            return result(notes=value, chapter_title='Ενότητα')
        if phase == 'reduce':
            calls.append(text)
            if text == '\n\n'.join(groups[0]):
                return result(notes='ONE TWO.' if mode == 'fit' else changed)
            if mode == 'fit':
                pytest.fail('A second reduction was requested after all notes fit.')
            return result(notes='TWO. ' + CAPTION)
        assert phase == 'synthesis'
        assert text.split('\n\n[Original closing transcript excerpt]\n', 1)[0] == '\n\n'.join(expected)
        return result(summary='Συνθετική δοκιμή.', key_points=['Όχι αξιολόγηση μοντέλου.'])

    run_summary(monkeypatch, 'el', segments, respond, events)
    assert segments == before
    assert len(calls) == (1 if mode == 'fit' else 2)
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    bad = deepcopy(effective)
    message = bad[-1]['request']['messages'][-1]
    message['content'] = message['content'].replace(expected[1] if mode == 'fit' else expected[0], changed)
    assert not evaluator.synthesis_inputs_preserved(chunks, bad)
