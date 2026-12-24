"""Regression from real archive QA artifact 16416514627; other cases synthetic."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments

SOURCE = ('The final decision concerned folder LA-27. It would remain private until Sofia explicitly approved its release. '
          'If she did not respond, the team would postpone publication rather than interpret silence as agreement. '
          'The last review session would begin at 16:30, and Maria would bring the yellow box. '
          'The meeting ended without approval to publish any additional interviews.')
OBSERVED = ('Το τελικό αποφασισμό αφορούσε το φάκελο LA-27. Θα παραμείνει διακριτικό μέχρι να εγκριθεί από τη Σοφία η αποστολή του. '
            'Αν δεν απαντήσει, οικονομία θα αναβαίνει τη δημοσίευση αντί να ερμηνεύσει την αποκλειστικότητα ως συμφωνία. '
            'Η τελευταία συνέντευξη θα ξεκινήσει στις 16:30, και η Μαρία θα φέρει το κίτρινο κουτί. '
            'Η συνάντηση έληξε χωρίς εγκρίση για δημοσίευση περισσότερων συνεντεύξεης.')


def test_actual_final_archive_paragraph_rejected():
    original, translated = segments(SOURCE), segments(OBSERVED)
    unchanged = deepcopy((original, translated))
    with pytest.raises(ai.EnhancementError, match='omitted the silence'):
        ai._translation_result(original, translated, 'en', 'el')
    assert (original, translated) == unchanged


@pytest.mark.parametrize('before,after,source,target,expected', [
    ('Rather than interpret silence as agreement, we wait.',
     'Αντί να ερμηνεύσουμε την αποκλειστικότητα ως συμφωνία, περιμένουμε.', 'en', 'el', True),
    ('Αντί να θεωρήσει τη σιωπή ως συναίνεση, θα περιμένει.',
     'Rather than consider exclusivity as consent, she will wait.', 'el', 'en', True),
    ('Rather than interpret silence as agreement, we wait.',
     'Αντί να θεωρήσουμε τη σιωπή συγκατάθεση, περιμένουμε.', 'en', 'el', False),
    ('Rather than interpret silence as agreement, we wait.',
     'Δεν θα θεωρήσουμε τη μη απάντηση συναίνεση.', 'en', 'el', False),
    ('Rather than interpret silence as agreement, we wait.',
     'Δεν θα θεωρήσουμε ότι συμφωνούν. Θα περιμένουμε απάντηση.', 'en', 'el', False),
    ('Rather than interpret exclusivity as agreement, we wait.',
     'Αντί να ερμηνεύσουμε την αποκλειστικότητα ως συμφωνία, περιμένουμε.', 'en', 'el', False),
    ('Rather than interpret silence as agreement, we wait. We discuss exclusivity too.',
     'Αντί να θεωρήσουμε τη σιωπή συναίνεση, περιμένουμε. Συζητάμε επίσης την αποκλειστικότητα.', 'en', 'el', False),
    ('We discuss exclusivity rather than interpret silence as agreement.',
     'Συζητάμε την αποκλειστικότητα αντί να ερμηνεύσουμε τη σιωπή ως συμφωνία.', 'en', 'el', False),
    ('Rather than interpret silence as agreement, we wait.',
     'Περιμένουμε. Η αποκλειστικότητα είναι άλλο θέμα.', 'en', 'el', False),
    ('Rather than interpret silence as agreement, we wait.',
     'Αντί να ερμηνεύσουμε την αποκλειστικότητα ως συμφωνία, περιμένουμε.', None, 'el', False),
])
def test_explicit_conflict_only(before, after, source, target, expected):
    assert ai._missing_silence_consent([before], [after], source, target) is expected


def test_request_local_contrast_hint():
    assert 'Silence-consent distinction' in ai._translation_context_guidance(segments(SOURCE), 'en', 'el')
    assert 'Silence-consent distinction' not in ai._translation_context_guidance(
        segments('The team will postpone publication until Friday.'), 'en', 'el')


def test_actual_bad_reply_not_admitted_to_translation(monkeypatch):
    before = 'If she did not respond, the team would postpone publication rather than interpret silence as agreement.'
    after = 'Αν δεν απαντήσει, οικονομία θα αναβαίνει τη δημοσίευση αντί να ερμηνεύσει την αποκλειστικότητα ως συμφωνία.'
    calls = install(monkeypatch, [[after], [after]])
    original = segments(before)
    unchanged = deepcopy(original)
    with pytest.raises(ai.EnhancementError, match='omitted the silence'):
        ai.translate_segments(original, 'el', 'en')
    assert len(calls) == 2 and original == unchanged
    assert 'Silence-consent distinction' in calls[0]['messages'][0]['content']


def test_contrast_uses_existing_bounded_retry(monkeypatch):
    before = 'If she did not respond, the team would postpone publication rather than interpret silence as agreement.'
    after = 'Αν δεν απαντήσει, οικονομία θα αναβαίνει τη δημοσίευση αντί να ερμηνεύσει την αποκλειστικότητα ως συμφωνία.'
    corrected = 'Αν δεν απαντούσε, η ομάδα θα ανέβαλλε τη δημοσίευση αντί να ερμηνεύσει τη σιωπή ως συμφωνία.'
    calls = install(monkeypatch, [[after], [corrected]])
    original = segments(before)
    unchanged = deepcopy(original)
    assert ai.translate_segments(original, 'el', 'en') == segments(corrected)
    assert len(calls) == 2 and original == unchanged
