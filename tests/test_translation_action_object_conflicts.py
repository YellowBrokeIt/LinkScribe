"""Actual be74329 artifact 16959377168; alternate recovery replies synthetic."""
from copy import deepcopy
import pytest
import enhancements as ai
from test_translation_near_copy import install, segments

FOLDER_SOURCE = ['Elena found a red folder, a blue cable, and a small microphone.', 'She returned only the folder to Kostas; she kept the cable and microphone for the recording.', 'The recording starts at 18:30, not at 18:03.']
FOLDER_INITIAL = ['Elena βρήκε ένα κόκκινο φάκος, ένα πράσινο καλώδιο και ένα μικρό μικρόφωνο.', 'Επέστρεψε μόνο το φάκος στο Κώστα; διατήρησε το καλώδιο και το μικρόφωνο για την ηχογραφήση.', 'Η ηχογραφήση ξεκινά στις 18:30, όχι στις  18:03.']
FOLDER_SAVED = ['Ελένα βρήκε ένα κόκκινο φάκελο, ένα μπλε καλώδιο και ένα μικρό μικροφώνο.', 'Επέστρεψε μόνο το φάκος στο Κώστα; διατήρησε το καλώδιο και το μικρόφωνο για την ηχογραφήση.', 'Η ηχογραφήση ξεκινά στις 18:30, όχι στις  18:03.']
ACTION_SOURCE = 'Nikos brought the microphones on Tuesday and checked their cables before anyone began recording. He copied the original files to the local archive, but he did not erase them from the recorder. Eleni asked him to keep the original filenames because several speakers had mentioned those names in their written notes. A new title could be added separately without replacing the old one.'
ACTION_INITIAL = 'Νίκος φέρνει τα μικρόφωνα τη Τρίτη και ελέγχει τα καλώδια πριν ξεκινήσει η ηχογράφηση. Αντιγράφησε τα αρχικά αρχεία στο επικινδύνευση, αλλά δεν τα διαγράφει από τη συσκευή ηχογράφησης. Ελένι ζήτησε από τον Νίκο να διατηρήσει τα αρχικά όνομα αρχείων, επειδή πολλοί ομιλητές αναφέρθηκαν σε αυτά τα όνο... (το κείμενο δεν έχει τελειώσει)'
ACTION_SAVED = 'Nikos αποφάσισε να φέρει τα μικρόφωνα τη Τρίτη και ελέγξει τα καλώδια πριν ξεκινήσει η ηχογραφία. Αποθήκευσε τα αρχικά αρχεία στο επικοινωνιακό αρχείο, αλλά δεν αφαιρέσει τα αρχεία από τη συσκευή ηχογράφησης. Η Ελένι ζήτησε από τον Νίκο να διατηρήσει τα αρχικά όνομα αρχείου γιατί πολλοί ομιλητές αναφέρθηκαν σε αυτά τα όνοα αρχείου στα γραπτά τους. Μπορεί να προστεθεί ένα νέο τίτλο χωρις να αντικατασταθεί το παλιό.'
FOLDER_GOOD = [FOLDER_SAVED[0], 'Επέστρεψε μόνο τον φάκελο στον Κώστα· κράτησε το καλώδιο και το μικρόφωνο για την ηχογράφηση.', FOLDER_SAVED[2]]
ACTION_GOOD = 'Ο Νίκος έφερε τα μικρόφωνα την Τρίτη και έλεγξε τα καλώδιά τους πριν αρχίσει κανείς να ηχογραφεί. Αντέγραψε τα αρχικά αρχεία στο τοπικό αρχείο, αλλά δεν τα διέγραψε από τη συσκευή ηχογράφησης. Η Ελένη του ζήτησε να διατηρήσει τα αρχικά ονόματα των αρχείων, επειδή αρκετοί ομιλητές τα είχαν αναφέρει στις γραπτές σημειώσεις τους. Ένας νέος τίτλος μπορούσε να προστεθεί χωριστά χωρίς να αντικατασταθεί ο παλιός.'


def test_actual_folder_saved_result_rejected():
    original = segments(*FOLDER_SOURCE)
    before = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match='folder into an optical lens'):
        ai._translation_result(original, segments(*FOLDER_SAVED), 'en', 'el')
    assert original == before


def test_folder_and_color_retry_both_affected_entries(monkeypatch):
    calls = install(monkeypatch, [FOLDER_INITIAL, FOLDER_GOOD[:2]])
    original = segments(*FOLDER_SOURCE)
    before = deepcopy(original)
    assert ai.translate_segments(original, 'el', 'en') == segments(*FOLDER_GOOD)
    assert len(calls) == 2 and original == before
    retry = calls[1]
    assert retry['response_schema']['properties']['translations']['minItems'] == 2
    assert FOLDER_SOURCE[0] in retry['messages'][1]['content']
    assert FOLDER_SOURCE[1] in retry['messages'][1]['content']
    assert FOLDER_SOURCE[2] not in retry['messages'][1]['content']
    assert 'not a φακός' in retry['messages'][0]['content']


def test_folder_bad_retry_rejected(monkeypatch):
    calls = install(monkeypatch, [FOLDER_INITIAL, FOLDER_SAVED[:2]])
    with pytest.raises(ai.EnhancementError, match='folder into an optical lens'):
        ai.translate_segments(segments(*FOLDER_SOURCE), 'el', 'en')
    assert len(calls) == 2


def test_actual_clipped_then_decision_retry_rejected(monkeypatch):
    calls = install(monkeypatch, [[ACTION_INITIAL], [ACTION_SAVED]])
    original = segments(ACTION_SOURCE)
    before = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match='completed action into a decision'):
        ai.translate_segments(original, 'el', 'en')
    assert len(calls) == 2 and original == before


def test_decision_recovery_uses_existing_allowance(monkeypatch):
    calls = install(monkeypatch, [[ACTION_SAVED], [ACTION_GOOD]])
    assert ai.translate_segments(segments(ACTION_SOURCE), 'el', 'en') == segments(ACTION_GOOD)
    assert len(calls) == 2 and 'completed past events' in calls[1]['messages'][0]['content']


@pytest.mark.parametrize('before,after,expected', [
    ('She returned the folder.', 'Επέστρεψε τον φακό.', True),
    ('She returned the folder.', 'Επέστρεψε τον φάκελο.', False),
    ('She returned the folder.', 'Επέστρεψε το αρχείο.', False),
    ('She returned the folder and lens.', 'Επέστρεψε τον φάκελο και τον φακό.', False),
    ('She returned the folder and camera.', 'Επέστρεψε τον φακό.', False),
    ('She returned the folder.\n\nHe took the camera.', 'Επέστρεψε τον φακό.\n\nΠήρε τη μηχανή.', True),
    ('She returned the lens.', 'Επέστρεψε τον φακό.', False),
])
def test_folder_lexical_controls(before, after, expected):
    assert bool(ai._folder_substitution_indices([before], [after], 'en', 'el')) is expected
    assert not ai._folder_substitution_indices([before], [after], None, 'el')


@pytest.mark.parametrize('before,after,expected', [
    ('Nikos brought the microphones.', 'Ο Νίκος αποφάσισε να φέρει τα μικρόφωνα.', True),
    ('She signed the agreement.', 'Αποφάσισε να υπογράψει τη συμφωνία.', True),
    ('They sent the report.', 'Αποφάσισαν να στείλουν την έκθεση.', True),
    ('She paid the bill.', 'Αποφάσισε να πληρώσει τον λογαριασμό.', True),
    ('She returned the books.', 'Αποφάσισε να επιστρέψει τα βιβλία.', True),
    ('She delivered the package.', 'Αποφάσισε να παραδώσει το πακέτο.', True),
    ('She brought the microphones.', 'Έφερε τα μικρόφωνα.', False),
    ('She planned to bring the microphones.', 'Αποφάσισε να φέρει τα μικρόφωνα.', False),
    ('When brought to the room, it was checked.', 'Αποφάσισε να φέρει το κουτί.', False),
    ('She brought the microphones, and they decided to test them.', 'Έφερε τα μικρόφωνα και αποφάσισαν να τα δοκιμάσουν.', False),
    ('She brought the microphones.\n\nHe left.', 'Αποφάσισε να φέρει τα μικρόφωνα.\n\nΈφυγε.', True),
    ('She brought the microphones.', 'Έφερε τα μικρόφωνα. Αποφάσισε να τα δοκιμάσει.', False),
    ('Did she bring the microphones?', 'Αποφάσισε να φέρει τα μικρόφωνα;', False),
])
def test_completed_action_controls(before, after, expected):
    assert bool(ai._completion_to_intention_indices([before], [after], 'en', 'el')) is expected
    assert not ai._completion_to_intention_indices([before], [after], 'el', 'en')


def test_clipped_recovery_warns_against_completed_action_drift(monkeypatch):
    """Both rejected replies match actual 199be79 artifact 17096291225."""
    calls = install(monkeypatch, [[ACTION_INITIAL], [ACTION_SAVED]])
    original = segments(ACTION_SOURCE)
    before = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match='completed action into a decision'):
        ai.translate_segments(original, 'el', 'en')
    assert len(calls) == 2 and original == before
    assert 'completed past events' not in calls[0]['messages'][0]['content']
    assert 'completed past events' in calls[1]['messages'][0]['content']


def test_clipped_recovery_preserves_corrected_reply_and_budget(monkeypatch):
    calls = install(monkeypatch, [[ACTION_INITIAL], [ACTION_GOOD]])
    original = segments(ACTION_SOURCE)
    before = deepcopy(original)
    assert ai.translate_segments(original, 'el', 'en') == segments(ACTION_GOOD)
    assert len(calls) == 2 and original == before
    assert 'completed past events' in calls[1]['messages'][0]['content']


def test_clipped_recovery_does_not_prime_unrelated_actions(monkeypatch):
    calls = install(monkeypatch, [['Ο καιρός είναι κα... (το κείμενο δεν έχει τελειώσει)'], ['Ο καιρός είναι καλός σήμερα.']])
    original = segments('The weather is good today.')
    assert ai.translate_segments(original, 'el', 'en') == segments('Ο καιρός είναι καλός σήμερα.')
    assert len(calls) == 2
    assert 'completed past events' not in calls[1]['messages'][0]['content']
