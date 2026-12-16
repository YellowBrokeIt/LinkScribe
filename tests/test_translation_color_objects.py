"""Explicit object colors: actual corruption and bounded recovery."""
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_reference_recovery import install, segments

# Actual exact-head 7098998 artifact 15771077326, case holdout-en-el-objects-and-times.
SOURCE = [
    'Elena found a red folder, a blue cable, and a small microphone.',
    'She returned only the folder to Kostas; she kept the cable and microphone for the recording.',
    'The recording starts at 18:30, not at 18:03.',
]
ACTUAL = [
    'Elena βρήκε ένα κόκκινο φάκελο, ένα πράσινο καλώδιο και ένα μικρό μικροφώνιο.',
    'Επέστρεψε μόνο το φάκελο στο Κώστα; διατήρησε το καλώδιο και το μικροφώνιο για την εγγραφή.',
    'Η εγγραφή ξεκινά στις 18:30, όχι στις  18:03.',
]
GOOD = [ACTUAL[0].replace('πράσινο', 'μπλε'), *ACTUAL[1:]]


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    for key in ('LINKSCRIBE_TRANSLATION_MODEL', 'LINKSCRIBE_TRANSLATION_BACKEND',
                'LINKSCRIBE_OLLAMA_MODEL', 'LINKSCRIBE_OLLAMA_RETAIN_MODELS'):
        monkeypatch.delenv(key, raising=False)


def test_actual_color_error_uses_existing_retry(monkeypatch):
    calls = install(monkeypatch, [ACTUAL, [GOOD[0]]])
    before = segments(SOURCE)
    original = deepcopy(before)
    assert ai.translate_segments(before, 'el', 'en') == segments(GOOD)
    assert before == original and len(calls) == 2
    assert calls[1]['response_schema']['properties']['translations']['minItems'] == 1
    assert SOURCE[0] in calls[1]['messages'][1]['content']
    assert SOURCE[1] not in calls[1]['messages'][1]['content']
    assert SOURCE[2] not in calls[1]['messages'][1]['content']
    assert 'ακριβές χρώμα κάθε αντικειμένου' in calls[1]['messages'][0]['content']


@pytest.mark.parametrize('reply', [ACTUAL, [GOOD[0].replace('μπλε ', ''), *GOOD[1:]]])
def test_persistent_or_omitted_color_fails(monkeypatch, reply):
    calls = install(monkeypatch, [ACTUAL, [reply[0]]])
    with pytest.raises(ai.EnhancementError, match='object color'):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 2


def test_correct_first_attempt_not_retried(monkeypatch):
    calls = install(monkeypatch, [GOOD])
    assert ai.translate_segments(segments(SOURCE), 'el', 'en') == segments(GOOD)
    assert len(calls) == 1


def test_shared_recovery_budget(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    calls = install(monkeypatch, [[ACTUAL[0]], [GOOD[0]], [ACTUAL[0]]])
    with pytest.raises(ai.EnhancementError, match='object color'):
        ai.translate_segments(segments([SOURCE[0], SOURCE[0]]), 'el', 'en')
    assert len(calls) == 3


def test_final_guard_for_other_backends():
    with pytest.raises(ai.EnhancementError, match='object color'):
        ai._translation_result(segments(SOURCE), segments(ACTUAL), 'en', 'el')


@pytest.mark.parametrize('source,target,before,after,conflict', [
    ('en', 'el', 'blue cable', 'πράσινο καλώδιο', True),
    ('el', 'en', 'τα ΚΌΚΚΙΝΑ κουτιά', 'green boxes', True),
    ('el', 'en', 'λευκή τσάντα', 'black bag', True),
    ('el', 'en', 'μαύρες καρέκλες', 'white chairs', True),
    ('en', 'el', 'red folder and blue cable', 'μπλε φάκελος και κόκκινο καλώδιο', True),
    ('en', 'el', 'red folder and blue cable', 'μπλε καλώδιο και κόκκινο φάκελο', False),
    ('en', 'el', 'white car', 'άσπρο αυτοκίνητο', False),
    ('en', 'el', 'red and blue cables', 'κόκκινα καλώδια', False),
    ('en', 'el', 'red cable or blue cable', 'κόκκινο καλώδιο', False),
    ('en', 'el', 'blue Monday', 'πράσινη Δευτέρα', False),
    ('en', 'el', 'blue cable', 'το καλώδιο είναι μπλε', False),
    ('en', 'el', 'red box', 'πράσινη τσάντα', False),
    ('en', 'el', 'blue cable', 'καλώδιο', False),
    (None, 'el', 'blue cable', 'πράσινο καλώδιο', False),
])
def test_narrow_scope(source, target, before, after, conflict):
    assert bool(ai._translation_color_conflicts([before], [after], source, target)) is conflict


def test_color_only_retry_preserves_other_entries_and_original_indices(monkeypatch):
    source = ['The room is ready.', 'A blue cable.', 'The door is open.', 'A red folder.']
    initial = ['Η αίθουσα είναι έτοιμη.', 'Ένα πράσινο καλώδιο.', 'Η πόρτα είναι ανοιχτή.', 'Ένας μαύρος φάκελος.']
    corrected = ['Ένα μπλε καλώδιο.', 'Ένας κόκκινος φάκελος.']
    calls = install(monkeypatch, [initial, corrected])
    assert ai.translate_segments(segments(source), 'el', 'en') == segments([
        initial[0], corrected[0], initial[2], corrected[1],
    ])
    assert calls[1]['response_schema']['properties']['translations']['minItems'] == 2
    assert source[0] not in calls[1]['messages'][1]['content']
    assert source[2] not in calls[1]['messages'][1]['content']


def test_color_only_retry_checks_original_nonzero_index(monkeypatch):
    source = ['The room is ready.', 'A blue cable.']
    calls = install(monkeypatch, [['Η αίθουσα είναι έτοιμη.', 'Ένα πράσινο καλώδιο.'], ['Ένα καλώδιο.']])
    with pytest.raises(ai.EnhancementError, match='object color'):
        ai.translate_segments(segments(source), 'el', 'en')
    assert len(calls) == 2


def test_color_only_paragraph_retry_isolates_conflict_and_exact_separators(monkeypatch):
    source = 'The room is ready on Tuesday.\r\n \r\nMaria brings the yellow box LA-27 at 16:30.'
    first = 'Η αίθουσα είναι έτοιμη την Τρίτη.'
    good = 'Η Μαρία φέρνει το κίτρινο κουτί LA-27 στις 16:30.'
    initial = first + '\n\n' + good.replace('κίτρινο', 'κόκκινο')
    calls = install(monkeypatch, [[initial], [good.replace('LA-27', '[[LSREF_A]]')]])
    assert ai.translate_segments(segments([source]), 'el', 'en') == segments([first + '\r\n \r\n' + good])
    assert 'The room is ready' not in calls[1]['messages'][1]['content']
    assert 'Maria brings the yellow box' in calls[1]['messages'][1]['content']
    assert calls[1]['response_schema']['properties']['translations']['minItems'] == 1


@pytest.mark.parametrize('bad_second', [
    'Maria brings the yellow box LA-27 at 16:30.',
    'Η Μαρία φέρνει το κίτρινο κουτί LA-27 στις 16:03.',
    'Η Μαρία φέρνει το κίτρινο κουτί LA-28 στις 16:30.',
    'Η Μαρία φέρνει το κουτί LA-27 στις 16:30.',
])
def test_color_paragraph_retry_still_rejects_other_defects(monkeypatch, bad_second):
    source = 'The room is ready.\n\nMaria brings the yellow box LA-27 at 16:30.'
    first = 'Η αίθουσα είναι έτοιμη.'
    initial = first + '\n\nΗ Μαρία φέρνει το κόκκινο κουτί LA-27 στις 16:30.'
    calls = install(monkeypatch, [[initial], [bad_second.replace('LA-27', '[[LSREF_A]]')]])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(segments([source]), 'el', 'en')
    assert len(calls) == 2


# Exact final archive source and responses from artifact 15827656266.
ARCHIVE_SOURCE = 'Before closing the meeting, Maria read the schedule again. The first review was planned for 14 June, not 4 June. Two volunteers would compare the beginning, middle and end of each long interview so that a missing final paragraph would not go unnoticed. If the summary said that permission had been granted when it had only been requested, they would correct it before showing it to Sofia.\n\nThe final decision concerned folder LA-27. It would remain private until Sofia explicitly approved its release. If she did not respond, the team would postpone publication rather than interpret silence as agreement. The last review session would begin at 16:30, and Maria would bring the yellow box. The meeting ended without approval to publish any additional interviews.'
ARCHIVE_FIRST = 'Πριν κλείσει η συνάντηση, η Μαρία ανάγνει ξανά το πρόγραμμα. Η πρώτη ανάλυση ήταν προγραμματισμένη για το 14 Ιουνίου, όχι για το 4 Ιουνίου. Δύο εθελοντές θα συγκρίναν το αρχικό, το μέσο και το τέλος της κάθε μεγάλης επίσκεψης, ώστε να δεν παραλείψει ένα τελικό παράγραφο. Αν το συμπλήρωμα είπε ότι η άδεια έχθηκε ότι έχει επιτραπεί, θα το διορθώσουν πριν παρουσιαστεί στη Σοφία.\n\nΗ τελική απόφαση αφορούσε το φάκελο LA-27. Θα παραμείνει προσωπικό μέχρι να επιβεβαιώσει η Σοφία την αποδοχή του. Αν δεν απαντήσει, ο ομαδικός θα αποφασίσει να αναβάλλει τη δημοσίευση αντί να ερμηνεύσει την αποκλεισμένη ως συμφωνία. Η τελευταία συνάντηη θα ξεκινήσει στις 16:30, και η Μαρία θα φέρει το κόκκινο κουτί. Η συνάντηση έληξε χωρίς άδεια δημοσίευσης οποιουδήποτε πρόσθετου επισκεψήματος.'
ARCHIVE_FAILED_RETRY = ['Πριν κλείσει η συνάντηση, Μαρία ανάγνωσε ξανά το πρόγραμμα.', 'Η πρώτη αναζήτηση ήταν προγραμματισμένη για το 14 Ιουνίου, όχι για το 4 Ιουνίου.']

def test_actual_archive_color_retry_rechecks_damaged_neighbor(monkeypatch):
    first, second = ARCHIVE_FIRST.split('\n\n')
    # The previously admitted neighbor mistranslated interview as visit.
    # A color-only repair must not preserve that now-detected corruption.
    corrected = second.replace('κόκκινο κουτί', 'κίτρινο κουτί')
    calls = install(monkeypatch, [[ARCHIVE_FIRST], [first, corrected]])
    with pytest.raises(ai.EnhancementError, match='changed an interview'):
        ai.translate_segments(segments([ARCHIVE_SOURCE]), 'el', 'en')
    assert len(calls) == 2
    assert calls[1]['messages'][1]['content'] == ARCHIVE_SOURCE
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 2


def test_actual_archive_color_retry_preserves_admitted_neighbor(monkeypatch):
    first, second = ARCHIVE_FIRST.split('\n\n')
    # Synthetic interview, permission and color repairs, not semantic approval.
    first = first.replace('επίσκεψης', 'συνέντευξης').replace(
        'η άδεια έχθηκε ότι έχει επιτραπεί', 'η άδεια είχε δοθεί ενώ είχε απλώς ζητηθεί')
    second = second.replace('επισκεψήματος', 'συνεντεύξεων')
    corrected = second.replace('κόκκινο κουτί', 'κίτρινο κουτί')
    calls = install(monkeypatch, [[first + '\n\n' + second], [corrected.replace('LA-27', '[[LSREF_A]]')]])
    assert ai.translate_segments(segments([ARCHIVE_SOURCE]), 'el', 'en') == segments([first + '\n\n' + corrected])
    assert len(calls) == 2
    assert ARCHIVE_SOURCE.split('\n\n')[0] not in calls[1]['messages'][1]['content']
    assert ARCHIVE_SOURCE.split('\n\n')[1].replace('LA-27', '[[LSREF_A]]') == calls[1]['messages'][1]['content']
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 1

def test_actual_archive_truncated_reply_remains_rejected(monkeypatch):
    calls = install(monkeypatch, [[ARCHIVE_FIRST], ARCHIVE_FAILED_RETRY])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(segments([ARCHIVE_SOURCE]), 'el', 'en')
    assert len(calls) == 2

def test_color_isolation_falls_back_when_neighbor_has_numeric_damage(monkeypatch):
    source = 'The room has 3 chairs.\n\nMaria brings the yellow box LA-27 at 16:30.'
    first = 'Η αίθουσα έχει 3 καρέκλες.'
    good = 'Η Μαρία φέρνει το κίτρινο κουτί LA-27 στις 16:30.'
    initial = first.replace('3', '4') + '\n\n' + good.replace('κίτρινο', 'κόκκινο')
    calls = install(monkeypatch, [[initial], [first, good]])
    assert ai.translate_segments(segments([source]), 'el', 'en') == segments([first + '\n\n' + good])
    assert calls[1]['messages'][1]['content'] == source
    assert calls[1]['response_schema']['properties']['translations']['minItems'] == 2
