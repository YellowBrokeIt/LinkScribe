"""Recorded archive request 3/4, artifact 16489534914. Corrected replies are synthetic."""
from copy import deepcopy
import pytest
import enhancements as ai
from test_translation_near_copy import install, segments

SOURCE = 'The next discussion concerned a receipt showing €12.50 for replacement batteries. Eleni said that it was not a charge of €125.00 and asked Maria to check the decimal point before entering the amount. A separate donation was 3000 sats, not 30000 sats. Nobody claimed that the donation and the battery expense had the same value, and neither amount should be silently combined with the other.'
BAD = 'Η επόμενη συζήτηση αφορούσε μια απόδειξη που δείχνει €12.50 για ανταλλακτικές μπαταρίες. Eleni είπε ότι δεν ήταν ένας χαρτοφυλάκιος €125.00 και ζήτησε από την Maria να ελέγξει το δεκαδικό ψηφίο πριν εισαγάγει το ποσό. Ένα αποκλειστικό πρόσθετο ήτα: 3000 σάτ, όχι 30000 σάτ. Κανείς δεν έχει προτείνει ότι το πρόσθετο και το κόστος των μπαταριών έχουν την ίδια αξία, και οι δύο ποσόι δεν θα πρέπει να συνδυαστούν ακίνδυνα με το άλλο.'
COPY = 'The next discussion concerned a receipt showing €12.50 for replacement batteries. Eleni said that it was not a charge of €125.00 and asked Maria to check the decimal point before entering the amount. A separate donation was 3000 sats, not ... (truncated)'



def test_actual_bad_donation_is_not_accepted():
    original, result = segments(SOURCE), segments(BAD)
    unchanged = deepcopy((original, result))
    with pytest.raises(ai.EnhancementError, match="monetary donation into an add-on"):
        ai._translation_result(original, result, "en", "el")
    assert (original, result) == unchanged


def test_actual_copy_then_bad_retry_is_rejected(monkeypatch):
    calls = install(monkeypatch, [[COPY], [BAD]])
    original = segments(SOURCE)
    unchanged = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match="monetary donation into an add-on"):
        ai.translate_segments(original, "el", "en")
    assert original == unchanged and len(calls) == 2
    for call in calls:
        assert "Monetary donation means" in call["messages"][0]["content"]


def test_aligned_paragraph_cannot_hide_error():
    original = segments(SOURCE + "\n\nA donation of €10 was received.")
    result = segments(BAD + "\n\nΠαραλήφθηκε δωρεά €10.")
    with pytest.raises(ai.EnhancementError, match="monetary donation into an add-on"):
        ai._translation_result(original, result, "en", "el")


@pytest.mark.parametrize("before,after", [
    ("A donation of €12 was received.", "Παραλήφθηκε δωρεά €12."),
    ("A €12 donation was received.", "Παραλήφθηκε οικονομική συνεισφορά €12."),
    ("The donation was €12.", "Η χορηγία ήταν €12."),
    ("The donation was €12 and the supplement was €3.", "Η δωρεά ήταν €12 και το πρόσθετο €3."),
    ("The donation was €12 and the supplement was €3.", "Το πρόσθετο ήταν €12 και €3."),
    ("The books were a donation. The add-on cost €12.", "Τα βιβλία ήταν δωρεά. Το πρόσθετο κόστισε €12."),
    ("The books were a donation. The receipt showed €12.", "Το πρόσθετο ήταν βιβλία. Η απόδειξη έδειχνε €12."),
    ("The supplement cost €12.", "Το πρόσθετο κόστισε €12."),
])
def test_correct_or_ambiguous_pairs_are_not_rejected(before, after):
    ai._check_translation_monetary_donation(segments(before), segments(after), "en", "el")


@pytest.mark.parametrize("text,expected", [
    ("A donation of €12 was received.", True),
    ("A €12 donation was received.", True),
    ("A donation was 3000 sats.", True),
    ("A donation: €12.", True),
    ("A donation of books. A receipt showed €12.", False),
    ("The donated books were stored.", False),
    ("A supplement cost €12.", False),
])
def test_prompt_is_source_local(text, expected):
    assert ai._explicit_monetary_donation(text) is expected
    assert ("Monetary donation means" in ai._translation_context_guidance(segments(text), "en", "el")) is expected
    assert "Monetary donation means" not in ai._translation_context_guidance(segments(text), "el", "en")


def test_synthetic_corrected_term_keeps_metadata(monkeypatch):
    # Only the observed wrong term is replaced, not an approval of other prose.
    corrected = BAD.replace("Ένα αποκλειστικό πρόσθετο ήτα", "Μια ξεχωριστή δωρεά ήταν").replace("το πρόσθετο", "η δωρεά").replace("ένας χαρτοφυλάκιος", "μια χρέωση")
    calls = install(monkeypatch, [[COPY], [corrected]])
    original = segments(SOURCE)
    # The independent final projection also restores the recorded amount scope.
    expected = corrected.replace("οι δύο ποσόι δεν θα πρέπει να συνδυαστούν ακίνδυνα με το άλλο",
                                 "κανένα από τα δύο ποσά δεν πρέπει να συνδυαστεί σιωπηρά με το άλλο")
    assert expected != corrected
    assert ai.translate_segments(original, "el", "en") == segments(expected)
    assert len(calls) == 2
