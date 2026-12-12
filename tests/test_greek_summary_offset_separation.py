"""Recording offsets are metadata, not event times in selected note text."""
from copy import deepcopy

import pytest
import enhancements as e
from test_greek_summary_length_recovery import evaluator, length_failure, result, run_summary


def test_exact_selected_note_separates_only_recording_offset():
    choice = '[90.5s] [speaker="Speaker 1"] Στις 17:30, μετά από 90.5s, επιβεβαιώθηκε η απόφαση.'
    assert e._compact_selected_note_text(choice) == choice.split('] ', 1)[1]
    assert e._compact_selected_note_text('[0.0s] [90.5s] Πραγματικό κείμενο.') == '[90.5s] Πραγματικό κείμενο.'


def test_invalid_offset_wrapper_is_not_silently_removed():
    with pytest.raises(e.EnhancementError, match='recording offset'):
        e._compact_selected_note_text('Η Μαρία μίλησε στις 90.5s.')


def test_exact_map_selection_reaches_synthesis_without_offset_not_speaker(monkeypatch):
    segments = [{'start': 90.5, 'speaker': 'Speaker 1',
                 'text': 'Η συνάντηση θα γίνει στις 17:30. Δεν εγκρίθηκε δημοσίευση. ' + 'α' * 780},
                {'start': 180.5, 'speaker': 'Speaker 2',
                 'text': 'Δεν εγκρίθηκε η δαπάνη. Η συνάντηση εκκρεμεί. ' + 'β' * 780}]
    case = {'segments': segments, 'source_language': 'el'}
    original, events, selected = deepcopy(segments), [], []
    chunks = e._summary_source_chunks(segments, source_language='el')
    assert len(chunks) == 2
    def respond(phase, request):
        if phase == 'map':
            if not events:
                return length_failure()
            note = request['format']['properties']['notes']['enum'][0]
            selected.append(note)
            return result(notes=note, chapter_title='Ενότητα')
        assert phase == 'synthesis'
        user = request['messages'][-1]['content']
        expected = '\n\n'.join(note.split('] ', 1)[1] for note in selected)
        assert user.split('\n\n[Original closing transcript excerpt]\n', 1)[0] == expected
        assert '[speaker="Speaker 1"]' in user and '17:30' in user
        return result(summary='Δοκιμή.', key_points=['Δοκιμή.'])
    summary = run_summary(monkeypatch, 'el', segments, respond, events)
    assert segments == original
    assert [c['start'] for c in summary['chapters']] == [90.5, 180.5]
    assert evaluator.source_requests_preserve_source(case, chunks, events)
    effective = evaluator.effective_summary_requests(case, events, chunks)
    assert evaluator.synthesis_inputs_preserved(chunks, effective)
    for wrong in ('[90.5s] ', 'speaker', '17:30'):
        changed = deepcopy(effective)
        message = changed[-1]['request']['messages'][-1]
        if wrong == '[90.5s] ':
            message['content'] = wrong + message['content']
        else:
            message['content'] = message['content'].replace(wrong, 'WRONG', 1)
        assert not evaluator.synthesis_inputs_preserved(chunks, changed)
