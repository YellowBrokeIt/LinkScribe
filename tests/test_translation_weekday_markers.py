"""Retained actual response from artifact 15713966846; masked success synthetic."""
from copy import deepcopy
import unicodedata
import pytest
import enhancements as ai
from translation_weekdays import protect_genitive_weekdays, restore_genitive_weekdays
from test_translation_near_copy import install, segments

ACTUAL_SOURCE = 'Ένας εθελοντής διάβασε από το πρόχειρο κείμενο ότι «η Άννα ακύρωσε τη δράση». Η Άννα τον διόρθωσε: δεν είχε ακυρώσει ολόκληρη τη δράση, αλλά μόνο την απογευματινή συνάντηση της Τετάρτης. Η συνάντηση της Πέμπτης θα γινόταν κανονικά. Ζήτησε να παραμείνει η διόρθωση στο τελικό κείμενο, ώστε μια σύντομη περίληψη να μη δημιουργήσει τη λανθασμένη εντύπωση ότι έκλεισε η βιβλιοθήκη.'
ACTUAL_BAD = "A volunteer read from the draft text that 'Anna canceled the action.' Anna corrected it: she had not canceled the entire action, but only the Wednesday afternoon meeting. The Friday meeting would proceed as usual. She requested that the correction remain in the final text so that a brief summary would not create the false impression that the library had closed."
MARKED = ACTUAL_BAD.replace("Wednesday", "[[LSDAY_A]]").replace("Friday", "[[LSDAY_B]]")
CORRECTED = ACTUAL_BAD.replace("Friday", "Thursday")


def test_actual_failure_gets_distinct_bounded_retry(monkeypatch):
    records = segments(ACTUAL_SOURCE)
    before = deepcopy(records)
    calls = install(monkeypatch, [[ACTUAL_BAD], [MARKED]])
    assert ai.translate_segments(records, "en", "el") == segments(CORRECTED)
    assert records == before and len(calls) == 2
    assert calls[0]["response_schema"] == calls[1]["response_schema"]
    assert calls[1]["messages"][1]["content"].endswith(ai._translation_json([
        ACTUAL_SOURCE.replace("Τετάρτης", "[[LSDAY_A]]").replace("Πέμπτης", "[[LSDAY_B]]")]))
    assert '"markers":["[[LSDAY_A]]","[[LSDAY_B]]"]' in calls[1]["messages"][0]["content"]
    assert "Wednesday =" not in calls[1]["messages"][0]["content"]


@pytest.mark.parametrize("bad", [
    ACTUAL_BAD, MARKED.replace("[[LSDAY_B]]", ""),
    MARKED.replace("[[LSDAY_B]]", "[[LSDAY_A]]"),
    MARKED.replace("[[LSDAY_A]]", "[[LSDAY_C]]"),
    MARKED.replace("[[LSDAY_A]]", "[[lsday_A]]"),
    MARKED.replace("[[LSDAY_A]]", "[[LSDAY_B]]").replace("[[LSDAY_B]]", "[[LSDAY_A]]", 1).replace("[[LSDAY_B]]", "[[LSDAY_C]]"),
    MARKED + " On Friday.", MARKED + " [[LSDAY_C]]", MARKED + " [[broken]]",
    MARKED.replace("[[LSDAY_A]]", "x[[LSDAY_A]]"),
    "[[LSDAY_A]] [[LSDAY_B]]",
])
def test_bad_recovery_fails_closed(monkeypatch, bad):
    calls = install(monkeypatch, [[ACTUAL_BAD], [bad]])
    with pytest.raises(ai.EnhancementError, match="named weekday"):
        ai.translate_segments(segments(ACTUAL_SOURCE), "en", "el")
    assert len(calls) == 2


def test_reordering_and_cross_entry_reassignment_rejected():
    _, ledger = protect_genitive_weekdays(["Η συνάντηση της Τετάρτης.", "Η συνάντηση της Πέμπτης."], [True, True], "el", "en")
    with pytest.raises(ValueError):
        restore_genitive_weekdays(["Meeting [[LSDAY_B]].", "Meeting [[LSDAY_A]]."], ledger)
    _, ledger = protect_genitive_weekdays([ACTUAL_SOURCE], [True], "el", "en")
    with pytest.raises(ValueError):
        restore_genitive_weekdays(["Meeting [[LSDAY_B]]. Meeting [[LSDAY_A]]."], ledger)


@pytest.mark.parametrize("text,whole", [
    ("Η συνάντηση της τρίτης ομάδας.", True),
    ("Η συνάντηση της Τρίτης ομάδας.", True),
    ("Η συνάντηση της Παρασκευής.", True),
    ("Η συνάντηση της Κυριακής.", True),
    ("Η συνάντηση της Πέμπτης.", False),
    ("Η συνάντηση της Πέμπτης. [[other]]", True),
    ("Η συνάντηση της Πέμπτης. lsday", True),
    ("Η συνάντηση της Πέμπτης. Την Παρασκευή, θα φύγει.", True),
    (unicodedata.normalize("NFD", ACTUAL_SOURCE), True),
    ("Η συνάντηση της Πέμπτης. " * 27, True),
])
def test_conservative_admission(text, whole):
    assert protect_genitive_weekdays([text], [whole], "el", "en") is None


def test_internal_fragment_occurrences_are_protected():
    masked, ledger = protect_genitive_weekdays([ACTUAL_SOURCE], [False], "el", "en")
    assert masked[0] == ACTUAL_SOURCE.replace("Τετάρτης", "[[LSDAY_A]]").replace("Πέμπτης", "[[LSDAY_B]]")
    assert restore_genitive_weekdays([MARKED], ledger) == [CORRECTED]


def test_input_budget_declines_mask(monkeypatch):
    monkeypatch.setattr(ai, "MAX_JSON_TRANSLATION_INPUT_BYTES", 1000)
    # Exercise exact unchanged unmasked retry when protection would exceed cap.
    monkeypatch.setattr(ai, "protect_genitive_weekdays", lambda *_: (["x" * 1001], [[]]))
    calls = install(monkeypatch, [[ACTUAL_BAD], [CORRECTED]])
    assert ai.translate_segments(segments(ACTUAL_SOURCE), "en", "el") == segments(CORRECTED)
    assert calls[0]["messages"][1] == calls[1]["messages"][1]
