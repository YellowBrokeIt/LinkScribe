"""Actual 7e6539a paragraph, artifact 17694393071, request index 4.
Corrected responses are synthetic; no claim of fresh model inference.
"""
from copy import deepcopy
import enhancements as ai
import pytest
from test_translation_clipped_satoshi_unit import install, segments, settings

SOURCE = 'The next discussion concerned a receipt showing €12.50 for replacement batteries. Eleni said that it was not a charge of €125.00 and asked Maria to check the decimal point before entering the amount. A separate donation was 3000 sats, not 30000 sats. Nobody claimed that the donation and the battery expense had the same value, and neither amount should be silently combined with the other.'
ACTUAL = 'Το επόμενο συζήτηση αφορούσε μια απόδειξη που δείχνει €12,50 για ανταλλακτικές μπαταρίες. Ελένι υποστήριξε ότι δεν ήταν ένας χαρτοφυλάκιος €125,00 και ζήτησε από τη Μαρία να ελέγξει το δεκαδικό σημείο πριν εισαγάγει το ποσό. Ένα αποκλειστικό δωρεά ήταν 3000 σάτ, όχι 30000 σάτ. Κανείς δεν έχει προσδιορίσει ότι η δωρεά και η κόστος των μπαταριών έχουν την ίδια αξία, και οι δύο ποσόι δεν πρέπει να συνδυαστούν αναπόσπαστα με το άλλο.'
# Synthetic complete replacement of the observed noun/grammar, not a semantic certification.
CORRECTED = ACTUAL.replace("ένας χαρτοφυλάκιος", "μια χρέωση")


def test_actual_bad_charge_not_saved():
    original, result = segments([SOURCE]), segments([ACTUAL])
    snapshot = deepcopy((original, result))
    with pytest.raises(ai.EnhancementError, match="financial charge into a portfolio"):
        ai._translation_result(original, result, "en", "el")
    assert (original, result) == snapshot


@pytest.mark.parametrize("before,after,conflict", [
    ("A charge of €12.50 was disputed.", "Ένα χαρτοφυλάκιο €12,50 αμφισβητήθηκε.", True),
    ("A charge of €12.50 was disputed.", "Μια χρέωση €12,50 αμφισβητήθηκε.", False),
    ("The charge was 500 sats.", "Το χαρτοφυλάκιο ήταν 500 σατόσι.", True),
    ("A charge of €12.50 and a portfolio of €15.", "Ένα χαρτοφυλάκιο €12,50 και ένα χαρτοφυλάκιο €15.", False),
    ("A charge of €12.50 and a receipt of €12.50.", "Ένα χαρτοφυλάκιο €12,50 και μια απόδειξη €12,50.", False),
    ("A charge of €12.50 and a receipt of €15.", "Μια χρέωση €12,50 και ένα χαρτοφυλάκιο €15.", False),
    ("A charge of 12 soldiers.", "Ένα χαρτοφυλάκιο 12 στρατιωτών.", False),
    ("A charge of -€12.50 was disputed.", "Ένα χαρτοφυλάκιο €12,50 αμφισβητήθηκε.", False),
    ("A charge of €12.50 was disputed.", "Ένα χαρτοφυλάκιο €12,51 αμφισβητήθηκε.", False),
])
def test_amount_bound_conflict(before, after, conflict):
    assert ai._financial_charge_conflict(before, after, "en", "el") is conflict
    assert not ai._financial_charge_conflict(before, after, "el", "en")


@pytest.mark.parametrize("text,expected", [(SOURCE, True), ("The charge was 500 sats.", True),
                                           ("A charge of 12 soldiers.", False), ("A portfolio of €15.", False)])
def test_hint_context(text, expected):
    assert ("A monetary charge is" in ai._translation_context_guidance(segments([text]), "en", "el")) is expected
    assert "A monetary charge is" not in ai._translation_context_guidance(segments([text]), "el", "en")


@pytest.mark.parametrize("bad", [None, "repeat", "amount", "shape", "copy"])
def test_only_one_complete_entry_recovery(monkeypatch, bad):
    original = segments([SOURCE]); snapshot = deepcopy(original)
    reply = {None: [CORRECTED], "repeat": [ACTUAL], "amount": [CORRECTED.replace("125,00", "126,00")],
             "shape": [], "copy": [SOURCE]}[bad]
    calls, controls = install(monkeypatch, [[ACTUAL], reply])
    if bad:
        with pytest.raises(ai.EnhancementError):
            ai.translate_segments(original, "el", "en")
    else:
        assert ai.translate_segments(original, "el", "en") == segments([CORRECTED])
    assert original == snapshot and len(calls) == 2 and controls
    assert "A monetary charge is" in calls[0]["messages"][0]["content"]
    assert "A monetary charge is" in calls[1]["messages"][0]["content"]
    assert calls[1]["messages"][1] == {"role": "user", "content": SOURCE}
    for key in ("model", "options", "think", "stream"):
        assert calls[1][key] == calls[0][key]


def test_unchanged_valid_charge_does_not_retry(monkeypatch):
    calls, controls = install(monkeypatch, [[CORRECTED]])
    assert ai.translate_segments(segments([SOURCE]), "el", "en") == segments([CORRECTED])
    assert len(calls) == 1 and controls


def test_spent_retry_stops_at_actual_charge_before_later_model_work(monkeypatch):
    from test_translation_spent_interview_sentences import FRAMING_PREFIX, SOURCE as LONG_SOURCE
    # Earlier unrelated count/action defects use explicitly synthetic corrections.
    # The fourth inference is the actual charge-conflict paragraph, not a fixture edit.
    original = segments([LONG_SOURCE]); snapshot = deepcopy(original)
    calls, controls = install(monkeypatch, FRAMING_PREFIX[:3] + [[ACTUAL]])
    with pytest.raises(ai.EnhancementError, match="financial charge into a portfolio"):
        ai.translate_segments(original, "el", "en")
    assert original == snapshot and len(calls) == 4 and controls


def test_other_paragraph_portfolio_does_not_mask_charge_conflict():
    before = SOURCE + "\n\nThe folder was closed."
    after = ACTUAL + "\n\nΟ φάκελος έκλεισε."
    with pytest.raises(ai.EnhancementError, match="financial charge into a portfolio"):
        ai._translation_result(segments([before]), segments([after]), "en", "el")
