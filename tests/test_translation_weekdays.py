"""Observed weekday substitutions in artifact 15709807898; synthetic repairs."""
from copy import deepcopy
import unicodedata

import pytest
import enhancements as ai
from translation_weekdays import weekday_guidance, weekday_substituted
from test_translation_near_copy import install, segments, SOURCE, GREEK
from test_translation_paragraph_loss import OMITTED

EN = "Nikos brought the microphones on Tuesday and checked their cables before anyone began recording."
EL_BAD = "Νίκος φέρνει τα μικρόφωνα τη Δευτέρα και ελέγχει τα καλώδια πριν ξεκινήσει η απομαγνητοαφώνηση."
EL_GOOD = "Ο Νίκος έφερε τα μικρόφωνα την Τρίτη και έλεγξε τα καλώδια πριν αρχίσει η ηχογράφηση."
EL = "Η Άννα τον διόρθωσε: δεν είχε ακυρώσει ολόκληρη τη δράση, αλλά μόνο την απογευματινή συνάντηση της Τετάρτης. Η συνάντηση της Πέμπτης θα γινόταν κανονικά."
EN_BAD = "Anna corrected it: she had not canceled the entire action, but only the Wednesday afternoon meeting. The Friday meeting would proceed as usual."
EN_GOOD = EN_BAD.replace("Friday", "Thursday")


@pytest.mark.parametrize("original,bad,good,source,target", [
    (EN, EL_BAD, EL_GOOD, "en", "el"), (EL, EN_BAD, EN_GOOD, "el", "en"),
])
def test_observed_substitution_uses_existing_retry(monkeypatch, original, bad, good, source, target):
    records = segments(original)
    before = deepcopy(records)
    masked_good = good.replace("Wednesday", "[[LSDAY_A]]").replace("Thursday", "[[LSDAY_B]]") if source == "el" else good
    calls = install(monkeypatch, [[bad], [masked_good]])
    assert ai.translate_segments(records, target, source) == segments(good)
    assert records == before and len(calls) == 2
    if source == 'el':
        assert '[[LSDAY_A]]' in calls[1]['messages'][1]['content']
        assert '[[LSDAY_B]]' in calls[1]['messages'][1]['content']
    else:
        assert calls[0]['messages'][1] == calls[1]['messages'][1]
    assert calls[0]['response_schema'] == calls[1]['response_schema']
    assert all('Preserve explicitly named weekdays' in c['messages'][0]['content'] for c in calls)


@pytest.mark.parametrize("original,bad,source,target", [(EN, EL_BAD, "en", "el"), (EL, EN_BAD, "el", "en")])
def test_persistent_substitution_fails_closed(monkeypatch, original, bad, source, target):
    calls = install(monkeypatch, [[bad], [bad]])
    with pytest.raises(ai.EnhancementError, match='named weekday'):
        ai.translate_segments(segments(original), target, source)
    assert len(calls) == 2


def test_actual_paragraph_retry_cannot_save_wrong_weekday(monkeypatch):
    calls = install(monkeypatch, [[OMITTED], GREEK.replace('την Τρίτη', 'τη Δευτέρα').split('\n\n')])
    with pytest.raises(ai.EnhancementError, match='named weekday'):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 2
    assert calls[1]['messages'][1]['content'] == SOURCE


def test_shared_retry_cannot_replay_earlier_batches(monkeypatch):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    calls = install(monkeypatch, [[EN], [EL_GOOD], [EL_BAD]])
    with pytest.raises(ai.EnhancementError, match='named weekday'):
        ai.translate_segments(segments(EN, EN), 'el', 'en')
    assert len(calls) == 3


def test_other_backends_final_guard():
    with pytest.raises(ai.EnhancementError, match='named weekday'):
        ai._translation_result(segments(EN), segments(EL_BAD), 'en', 'el')


@pytest.mark.parametrize('original,translated,source,target', [
    (EN, EL_GOOD, 'en', 'el'),
    (EL, EN_GOOD, 'el', 'en'),
    ('Πήγε την τρίτη εβδομάδα.', 'He went in the third week, on Monday.', 'el', 'en'),
    ('Μίλησε για την Κυριακή.', 'He spoke about Kyriaki on Monday.', 'el', 'en'),
    ('Συνάντησε την Παρασκευή.', 'He met Paraskevi on Tuesday.', 'el', 'en'),
    ('Η τρίτη συνάντηση ακυρώθηκε.', 'The third meeting was canceled.', 'el', 'en'),
    ('They met on Tuesday.', 'Συναντήθηκαν την τρίτη.', 'en', 'el'),
    ('They met on Tuesday.', 'Συναντήθηκαν την επόμενη ημέρα.', 'en', 'el'),
    ('They met on Tuesday and on Wednesday.', 'Συναντήθηκαν την Τρίτη και την επόμενη ημέρα.', 'en', 'el'),
    ('They met on Tuesday.', 'Συναντήθηκαν την Τρίτη και τη Δευτέρα.', 'en', 'el'),
    (EN, EL_BAD, None, 'el'),
    (EN, EN, 'en', 'en'),
])
def test_conservative_negative_controls(original, translated, source, target):
    assert not weekday_substituted(original, translated, source, target)


def test_accents_inflection_and_corrected_schedule_guidance():
    assert weekday_substituted(unicodedata.normalize('NFD', EL), EN_BAD, 'el', 'en')
    hint = weekday_guidance([EL], 'el', 'en')
    assert 'Wednesday = Τετάρτη' in hint and 'Thursday = Πέμπτη' in hint
    assert not weekday_guidance(['Η τρίτη εβδομάδα.'], 'el', 'en')
    assert not weekday_guidance(['Μίλησε για την Κυριακή.'], 'el', 'en')


def test_weekday_retry_cannot_succeed_by_dropping_the_day(monkeypatch):
    calls = install(monkeypatch, [[EL_BAD], [EL_GOOD.replace(' την Τρίτη', '')]])
    with pytest.raises(ai.EnhancementError, match='did not restore the original named weekday'):
        ai.translate_segments(segments(EN), 'el', 'en')
    assert len(calls) == 2


def test_explicit_recurrence_disambiguates_greek_personal_names():
    assert weekday_substituted('Κάθε Παρασκευή, συναντιούνται.', 'They meet every Monday.', 'el', 'en')
    assert weekday_substituted('Την επόμενη Κυριακή, θα φύγει.', 'She will leave on Tuesday.', 'el', 'en')
    assert not weekday_substituted('Συνάντησε την Κυριακή.', 'He met Kyriaki on Monday.', 'el', 'en')
