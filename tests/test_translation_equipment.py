"""Actual archive QA artifact 16468633115, requests 1, 3 and 4 (zero-based).
Corrected replies and edge cases are synthetic, not new inference evidence.
"""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments

RECORDER_SOURCE = 'Nikos brought the microphones on Tuesday and checked their cables before anyone began recording. He copied the original files to the local archive, but he did not erase them from the recorder. Eleni asked him to keep the original filenames because several speakers had mentioned those names in their written notes. A new title could be added separately without replacing the old one.'
RECORDER_BAD = 'Νίκος φέρνει τα μικρόφωνα τη Τρίτη και ελέγχει τα καλώδια πριν ξεκινήσει η εγγραφή. Αντιγράφησε τα αρχικά αρχεία στο επικοινωνιακό αρχείο, αλλά δεν τα διαγράφει από το μικρόφωνο. Η Ελένη του ζήτησε να διατηρήσει τα αρχικά όνομα αρχείου επειδή πολλοί ομιλητές αναφέρθηκαν στα όνομα αυτά στα γραπτά τους. Μπορεί να προστεθεί ένα νέο τίτλο χωρίς να αντικατασταθεί το παλιό.'
BATTERY_SOURCE = 'The next discussion concerned a receipt showing €12.50 for replacement batteries. Eleni said that it was not a charge of €125.00 and asked Maria to check the decimal point before entering the amount. A separate donation was 3000 sats, not 30000 sats. Nobody claimed that the donation and the battery expense had the same value, and neither amount should be silently combined with the other.'
BATTERY_COPY = 'The next discussion concerned a receipt showing €12.50 for replacement batteries. Eleni said that it was not a charge of €125.00 and asked Maria to check the decimal point before entering the amount. A separate donation was 3000 sats, not ... (truncated)'
BATTERY_BAD = 'Η επόμενη συζήτηση αφορούσε μια απόδειξη που δείχνει €12,50 για αντικατάσταση πυρομηχανικών. Eleni είπε ότι δεν ήταν ένας χαρτοφυλάκισμος €125,00 και ζήτησε από την Maria να ελέγξει το δεκαδικό ψηφίο πριν εισαγάγει το ποσό. Ένα αποκλειστικό δωρεά ήτα: 3000 sats, όχι 30000 sats. Κανείς δεν έχει προτείνει ότι το δωρεά και το κόστος των πυρομηχανικών έχουν την ίδια αξία, και οι δύο ποσόι δεν θα πρέπει να συνδυαστούν ακίνδυνα με το άλλο.'


@pytest.mark.parametrize("before,after,message", [
    (RECORDER_SOURCE, RECORDER_BAD, "recording device into a microphone"),
    (BATTERY_SOURCE, BATTERY_BAD, "batteries into unrelated equipment"),
    (BATTERY_SOURCE + "\n\nThe spare batteries were saved.",
     BATTERY_BAD + "\n\nΟι ανταλλακτικές μπαταρίες φυλάχτηκαν.", "batteries into unrelated equipment"),
    ("He deleted the files from the voice recorder.",
     "Διέγραψε τα αρχεία από το μικρόφωνο.", "recording device into a microphone"),
])
def test_explicit_equipment_substitution(before, after, message):
    source, result = segments(before), segments(after)
    unchanged = deepcopy((source, result))
    with pytest.raises(ai.EnhancementError, match=message):
        ai._translation_result(source, result, "en", "el")
    assert (source, result) == unchanged


@pytest.mark.parametrize("before,after", [
    ("He deleted the files from the recorder.", "Διέγραψε τα αρχεία από τη συσκευή ηχογράφησης."),
    ("He deleted the files from the recorder.", "Διέγραψε τα αρχεία από το καταγραφικό."),
    ("He deleted the files from the recorder.", "Διέγραψε τα αρχεία από τη συσκευή."),
    ("He deleted the files from the recorder and from the microphone.",
     "Διέγραψε τα αρχεία από το καταγραφικό και από το μικρόφωνο."),
    ("He deleted the files from the microphone.", "Διέγραψε τα αρχεία από το μικρόφωνο."),
    ("The replacement batteries were expensive.", "Οι ανταλλακτικές μπαταρίες ήταν ακριβές."),
    ("The replacement batteries were expensive.", "Οι ανταλλακτικοί συσσωρευτές ήταν ακριβοί."),
    ("They bought replacement batteries and fireworks.", "Αγόρασαν μπαταρίες και πυρομηχανικά."),
    ("The battery of tests was large.", "Η σειρά δοκιμών ήταν μεγάλη."),
])
def test_correct_or_ambiguous_equipment(before, after):
    result = segments(after)
    assert ai._translation_result(segments(before), result, "en", "el") == result


def test_actual_recorder_response_is_rejected_without_new_inference(monkeypatch):
    source = segments(RECORDER_SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, [[RECORDER_BAD]])
    with pytest.raises(ai.EnhancementError, match="recording device into a microphone"):
        ai.translate_segments(source, "el", "en")
    assert source == original and len(calls) == 1
    assert "Recording-device distinction" in calls[0]["messages"][0]["content"]


def test_actual_copy_then_bad_battery_retry_is_rejected(monkeypatch):
    source = segments(BATTERY_SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, [[BATTERY_COPY], [BATTERY_BAD]])
    with pytest.raises(ai.EnhancementError, match="batteries into unrelated equipment"):
        ai.translate_segments(source, "el", "en")
    assert source == original and len(calls) == 2
    for call in calls:
        assert "Electrical batteries are" in call["messages"][0]["content"]


def test_synthetic_battery_retry_keeps_metadata(monkeypatch):
    # Only the equipment word is changed here; this is deliberately not a
    # claim that the rest of the recorded translation is faithful.
    corrected = BATTERY_BAD.replace("πυρομηχανικών", "μπαταριών").replace("ένας χαρτοφυλάκισμος", "μια χρέωση")
    calls = install(monkeypatch, [[BATTERY_COPY], [corrected]])
    original = segments(BATTERY_SOURCE)
    unchanged = deepcopy(original)
    # The independent final projection also restores the recorded amount scope.
    expected = corrected.replace("οι δύο ποσόι δεν θα πρέπει να συνδυαστούν ακίνδυνα με το άλλο",
                                 "κανένα από τα δύο ποσά δεν πρέπει να συνδυαστεί σιωπηρά με το άλλο")
    assert expected != corrected
    assert ai.translate_segments(original, "el", "en") == segments(expected)
    assert original == unchanged and len(calls) == 2


def test_guidance_is_source_local_and_directional():
    for before, hint in [(RECORDER_SOURCE, "Recording-device distinction"),
                         (BATTERY_SOURCE, "Electrical batteries are")]:
        assert hint in ai._translation_context_guidance(segments(before), "en", "el")
        assert hint not in ai._translation_context_guidance(segments("The meeting ended."), "en", "el")
        assert hint not in ai._translation_context_guidance(segments(before), "en", "en")
    assert "Recording-device distinction" not in ai._translation_context_guidance(
        segments("The microphones were connected to the recorder."), "en", "el")
    assert "Electrical batteries are" not in ai._translation_context_guidance(
        segments("The battery of tests was long."), "en", "el")
