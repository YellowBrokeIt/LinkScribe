"""Request-local hints must not leak across unrelated transcript fragments."""
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_reference_recovery import install, segments


@pytest.mark.parametrize('source_lang,target,first,second,first_reply,second_reply', [
    ('en', 'el', 'The transcript of the recorded speech is ready.',
     'The next discussion concerned a receipt for replacement batteries.',
     'Το απομαγνητοφωνημένο κείμενο είναι έτοιμο.',
     'Η επόμενη συζήτηση αφορούσε μια απόδειξη για ανταλλακτικές μπαταρίες.'),
    ('el', 'en', 'Η απομαγνητοφώνηση της ηχογράφησης είναι έτοιμη.',
     'Η επόμενη συζήτηση αφορούσε μια απόδειξη για μπαταρίες.',
     'The transcription of the recording is ready.',
     'The next discussion concerned a receipt for batteries.'),
])
def test_domain_guidance_does_not_leak_into_unrelated_batch(monkeypatch, source_lang, target, first, second, first_reply, second_reply):
    monkeypatch.setattr(ai, 'MAX_TRANSLATION_BATCH_ITEMS', 1)
    source = segments([first, second])
    original = deepcopy(source)
    calls = install(monkeypatch, [[first_reply], [second_reply]])
    assert ai.translate_segments(source, target, source_lang) == segments([first_reply, second_reply])
    assert source == original and len(calls) == 2
    assert 'Audio-transcription terminology' in calls[0]['messages'][0]['content']
    assert 'Audio-transcription terminology' not in calls[1]['messages'][0]['content']


def test_partial_copy_retry_has_only_selected_context(monkeypatch):
    first = 'The transcript of the recorded speech is ready.'
    second = 'The next discussion concerned a receipt for replacement batteries.'
    first_reply = 'Το απομαγνητοφωνημένο κείμενο είναι έτοιμο.'
    second_reply = 'Η επόμενη συζήτηση αφορούσε μια απόδειξη για ανταλλακτικές μπαταρίες.'
    calls = install(monkeypatch, [[first_reply, second], [second_reply]])
    assert ai.translate_segments(segments([first, second]), 'el', 'en') == segments([first_reply, second_reply])
    assert len(calls) == 2
    assert 'Audio-transcription terminology' in calls[0]['messages'][0]['content']
    assert 'Audio-transcription terminology' not in calls[1]['messages'][0]['content']
    assert second in calls[1]['messages'][1]['content']
    assert first not in calls[1]['messages'][1]['content']


def test_long_segment_scope_uses_fragments_not_whole_segment(monkeypatch):
    # The actual archive case has several fragment requests despite having one
    # timestamped segment. Retain the original separator and timestamps.
    first = 'At the start of the community archive meeting, Maria counted 17 recorded interviews. Only 3 speakers had agreed to public release; the other recordings were still private.'
    second = 'The transcript of the recorded speech is ready. Translation into Greek has not started yet.'
    source = segments([first + '\n\n' + second])
    replies = ['Στην αρχή της συνάντησης του κοινοτικού αρχείου, η Μαρία μέτρησε 17 ηχογραφημένες συνεντεύξεις. Μόνο 3 ομιλητές είχαν συμφωνήσει στη δημοσίευση· οι υπόλοιπες ηχογραφήσεις παρέμεναν ιδιωτικές.', 'Το απομαγνητοφωνημένο κείμενο είναι έτοιμο. Η μετάφραση στα ελληνικά δεν έχει ξεκινήσει ακόμη.']
    monkeypatch.setattr(ai, 'MAX_JSON_TRANSLATION_INPUT_BYTES', 240)
    calls = install(monkeypatch, [[r] for r in replies])
    assert ai.translate_segments(source, 'el', 'en') == segments(['\n\n'.join(replies)])
    assert len(calls) == 2
    assert 'Audio-transcription terminology' not in calls[0]['messages'][0]['content']
    assert 'Audio-transcription terminology' in calls[1]['messages'][0]['content']
