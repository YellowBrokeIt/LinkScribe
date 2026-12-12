"""Prevent known instruction echoes from moving between generated fields."""
import pytest
import enhancements

DIRECT = 'A concise factual summary of the transcript content in English, at most 8 key points'
MAP = 'Summarizing transcript excerpt factually with strict adherence to stated facts. Preserving actors, quantities, negation, permission limits.'
GREEK_MAP = 'The task is to summarize a transcript excerpt factually in Greek, following specific constraints. Preserve quantities and permission limits.'


@pytest.mark.parametrize('placeholder', [DIRECT, MAP, GREEK_MAP, '  A CONCISE FACTUAL SUMMARY OF THE TRANSCRIPT CONTENT IN GREEK,\n at most 8 key points. '])
@pytest.mark.parametrize('field', ['notes','chapter_title','summary','key_points'])
def test_known_instruction_echo_cannot_move_to_another_output_field(placeholder, field):
    with pytest.raises(enhancements.EnhancementError, match='instruction placeholder'):
        if field == 'notes':
            enhancements._summary_note({'notes': placeholder}, enhancements.MAX_SUMMARY_NOTE_BYTES)
        elif field == 'chapter_title':
            enhancements._summary_title({'chapter_title': placeholder}, 'el')
        else:
            response = {'summary': 'Η Μαρία ενέκρινε την κράτηση.', 'key_points': ['Η κράτηση εγκρίθηκε.']}
            response[field] = [response[field][0], placeholder] if field == 'key_points' else placeholder
            enhancements._summary_result(response, [])


@pytest.mark.parametrize('text', ['Maria quoted "' + DIRECT + '" during the workshop.', 'Η Μαρία ενέκρινε την κράτηση.', 'Maria explained quantities and permission limits.', 'Maria quoted "summarizing transcript excerpt factually" while explaining quantities and permission limits.'])
def test_factual_language_preserved(text):
    assert enhancements._summary_note({'notes':text}, enhancements.MAX_SUMMARY_NOTE_BYTES) == text
    assert enhancements._summary_title({'chapter_title':text}, 'el') == text[:120]
    result=enhancements._summary_result({'summary':text, 'key_points':[text]}, [])
    assert result['summary']==text and result['key_points']==[text]


def test_prior_bounds_and_duplicate_check():
    with pytest.raises(enhancements.EnhancementError, match='oversized'):
        enhancements._summary_note({'notes':'α'*421}, enhancements.MAX_SUMMARY_NOTE_BYTES)
    with pytest.raises(enhancements.EnhancementError, match='duplicate'):
        enhancements._summary_result({'summary':'Meeting','key_points':['One point.','ONE POINT!']}, [])
    assert enhancements._summary_title({},'el')=='Ενότητα απομαγνητοφώνησης'
