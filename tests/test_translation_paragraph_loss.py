"""Actual target-language paragraph omission from 99a5dfd; repairs synthetic."""
from copy import deepcopy
import pytest
import enhancements as ai
from test_translation_near_copy import SOURCE, GREEK, install, segments

# Actual first response, artifact 15703634306, not a fabricated failure.
OMITTED = ("Στο αρχικό μέρος της συνεδρίας του κοινωνικού αρχείου, η Μαρία έλεγε 17 απομαγνητοφωνημένες επιστολές. "
           "Μόνο 3 ομιλητές έχουν συμφωνήσει να δημοσιοποιηθούν; τα άλλα απομαγνητοφωνημένα ήταν ακόμα προσωπικά. "
           "Απογράφηκε το αριθμό 42 σε ένα κίτρινο ετικέτα για να αναγνωριστεί η συστοιχία, όχι για να απαριθμήσει τις επιστολές. "
           "Το ομάδα συμφωνήθηκε ότι η ημιτονική του άτομου δεν πρέπει να αντιμετωπίζεται ως άδεια για δημοσίευση.")


def test_actual_omission_uses_single_existing_paragraph_recovery(monkeypatch):
    source = segments(SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, [[OMITTED], GREEK.split('\n\n')])
    assert ai.translate_segments(source, 'el', 'en') == segments(GREEK)
    assert source == original and len(calls) == 2
    assert calls[1]['messages'][-1]['content'] == SOURCE
    assert calls[1]['response_schema']['properties']['translations']['minItems'] == 2


def test_recovery_missing_entry_fails_closed(monkeypatch):
    calls = install(monkeypatch, [[OMITTED], [OMITTED]])
    with pytest.raises(ai.EnhancementError, match='expected number'):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 2


def test_later_omission_does_not_get_second_retry(monkeypatch):
    calls = install(monkeypatch, [[OMITTED], GREEK.split('\n\n'), [OMITTED]])
    with pytest.raises(ai.EnhancementError, match='paragraph'):
        ai.translate_segments(segments(SOURCE, SOURCE), 'el', 'en')
    assert len(calls) == 3


def test_complete_initial_response_not_retried(monkeypatch):
    calls = install(monkeypatch, [[GREEK]])
    assert ai.translate_segments(segments(SOURCE), 'el', 'en') == segments(GREEK)
    assert len(calls) == 1


def test_reverse_direction_crlf_restored(monkeypatch):
    source = 'Η ομάδα συζήτησε το σχέδιο.\r\n \r\nΤο αρχείο είναι έτοιμο.'
    first, second = 'The team discussed the plan.', 'The file is ready.'
    calls = install(monkeypatch, [[first], [first, second]])
    assert ai.translate_segments(segments(source), 'en', 'el') == segments(first + '\r\n \r\n' + second)
    assert len(calls) == 2


def test_other_backend_final_guard():
    with pytest.raises(ai.EnhancementError, match='paragraph'):
        ai._translation_result(segments(SOURCE), segments(OMITTED), 'en', 'el')


@pytest.mark.parametrize('before,after,expected', [
    ('a\nb', 'x y', False), ('a\n\nb', 'x y', True),
    ('a\r\n \r\nb', 'x\n\ny', False), ('a\n\nb', 'x\n\ny\n\nz', False),
    ('\n\na\n\n', 'x', False), ('a\n\n\n\nb', 'x\n\ny', False),
])
def test_paragraph_boundary_controls(before, after, expected):
    assert ai._missing_translation_paragraphs([before], [after], 'en', 'el') is expected
    assert not ai._missing_translation_paragraphs([before], [after], None, 'el')


def test_mixed_batch_omission_is_not_saved_without_eligible_recovery(monkeypatch):
    first = 'The room is ready.\n\nThe door is open.'
    other = 'The visitor is waiting.'
    calls = install(monkeypatch, [['Η αίθουσα είναι έτοιμη.', 'Ο επισκέπτης περιμένει.']])
    with pytest.raises(ai.EnhancementError, match='paragraph'):
        ai.translate_segments(segments(first, other), 'el', 'en')
    assert len(calls) == 1
