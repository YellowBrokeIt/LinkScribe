"""Replay the actual 32e34fe near-fit failure; final reply is synthetic."""
from copy import deepcopy
import hashlib

import pytest
import enhancements as e
from test_greek_summary_extractive_recovery import exposed_case, historical_reducer_case
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary
from test_greek_summary_permission_recompression import CHOICES, QUOTE, REDUCTIONS

# Actual QA 47622549517, artifact 15977341958, summary-evaluation.json
# SHA256 4d18096a7c54a39952af21e916ae75b6ac142969d4f180659e69bbb9a1324378.
SECOND_ROUND = [
    ('3daed45e08775efbdf79fd87eb6dff304dc93cd2f2ae879a64c6ac74baec28a3', REDUCTIONS[0][1]),
    ('8f1fb777014c229285ffb3ac53d44cf5764c01f9a2179d242a3942c1a4db84e0',
     ['Ομάδα επιλέγει μεγαλύτερα γράμματα και εντύπων για βελτίωση διαβασίμου υλικού.',
      'Διαβάσιμο υλικό απαιτείται από απόσταση χωρίς υπερβολική προσέγγιση στην οθόνη.']),
    ('c11e98b731ab23b2672d74533de495d69bbe84cf2e9d8f93f554957ca5de2776',
     ['54 εικόνες δημόσια επιλογή.', '72 φωτογραφίες ιδιωτικό αρχείο.']),
]


def test_actual_near_fit_preserves_quote_speech_and_skips_failed_third_round(monkeypatch):
    case = historical_reducer_case()
    segments, events, selected, reductions = case['segments'], [], [], []
    original = deepcopy(segments)
    chunks = e._summary_source_chunks(segments, source_language='el')
    quote = e._summary_excerpt(chunks[5])
    plain = '\n'.join(evaluator.expected_source_request([part])[len(f"[{part['start']:.1f}s] "):]
                      for part in chunks[5])
    assert len(quote.encode()) - len(plain.encode()) == 18

    def respond(phase, request):
        user = request['messages'][-1]['content']
        if phase == 'map':
            if not events:
                return length_failure()
            choice = CHOICES[len(selected)]
            note = QUOTE if choice is None else request['format']['properties']['notes']['enum'][choice]
            selected.append(note)
            return result(notes=note, chapter_title='Ενότητα')
        if phase == 'reduce':
            index = len(reductions)
            reductions.append(user)
            assert index < 6, 'The recorded third round was avoidable.'
            expected, facts = (REDUCTIONS + SECOND_ROUND)[index]
            assert hashlib.sha256(user.encode()).hexdigest() == expected
            assert request['options']['num_predict'] == 384
            return result(notes=facts)
        assert phase == 'synthesis' and len(user.encode()) == 3190
        assert plain in user and quote not in user
        for part in chunks[5]:
            assert part['text'] in user
        assert '[speaker="Speaker 1"] Στις λεζάντες' in user
        return result(summary='Συνθετική δοκιμή.', key_points=['Όχι αξιολόγηση μοντέλου.'])

    answer = run_summary(monkeypatch, 'el', segments, respond, events)
    assert len(reductions) == 6 and segments == original
    assert [chapter['start'] for chapter in answer['chapters']] == [group[0]['start'] for group in chunks]
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    for wrong in (plain.replace('Speaker 1', 'Speaker 2', 1), plain.replace('Δεν ήταν οδηγία', 'Ήταν οδηγία'), quote):
        bad = deepcopy(effective)
        final = bad[-1]['request']['messages'][-1]
        final['content'] = final['content'].replace(plain, wrong)
        assert not evaluator.synthesis_inputs_preserved(chunks, bad)


@pytest.mark.parametrize('kind,expected', [('fit', True), ('already_fits', False), ('too_large', False),
                                          ('ambiguous', False), ('unbound', False), ('duplicate_note', False),
                                          ('collision', False)])
def test_projection_only_for_unique_binding_that_alone_fits_budget(kind, expected):
    original = '[10.0s] [speaker="Speaker 1"] «[22.0s] quoted text» is false.'
    plain = '[speaker="Speaker 1"] «[22.0s] quoted text» is false.'
    notes = [original, 'α' * 1500]
    # Pad the joined notes to 3204 bytes, using actual encoded byte lengths.
    notes[1] += 'x' * (3204 - len('\n\n'.join(notes).encode()))
    assert len('\n\n'.join(notes).encode()) == 3204
    bindings = [(original, plain)]
    if kind == 'already_fits':
        notes[1] = notes[1][:-6]
    elif kind == 'too_large':
        notes[1] += 'xxxxxx'
    elif kind == 'ambiguous':
        bindings *= 2
    elif kind == 'unbound':
        bindings = []
    elif kind == 'duplicate_note':
        notes.append(original)
        notes[1] = notes[1][:-len(original.encode())-2]
    elif kind == 'collision':
        notes.append(plain)
        notes[1] = notes[1][:-len(plain.encode())-2]
    projected = e._fit_compact_quote_offsets(notes, bindings)
    assert (projected is not None) is expected
    if expected:
        assert projected == [plain, notes[1]]
        assert '[22.0s]' in projected[0]
        assert len('\n\n'.join(projected).encode()) <= 3200
