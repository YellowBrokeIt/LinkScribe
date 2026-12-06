"""Regression controls for exact-head language failures on 2026-12-04."""
import pytest
import enhancements as ai
from test_translation_reference_recovery import install, segments


@pytest.mark.parametrize('source_lang,target,source,first,broken,correct', [
    ('en', 'el', 'The transcript of the recorded speech is ready.\n\nMaria brings the yellow box LA-27 at 16:30.',
     'Το απομαγνητοφωνημένο κείμενο είναι έτοιμο.',
     'Η Μαρία φέρνει το κόκκινο κουτί LA-27 στις 16:30.',
     'Η Μαρία φέρνει το κίτρινο κουτί LA-27 στις 16:30.'),
    ('el', 'en', 'Το κείμενο είναι έτοιμο.\n\nΗ Μαρία φέρνει το κίτρινο κουτί LA-27 στις 16:30.',
     'The text is ready.', 'Maria brings the red box LA-27 at 16:30.',
     'Maria brings the yellow box LA-27 at 16:30.'),
])
def test_isolated_color_retry_is_raw_scoped_and_single(monkeypatch, source_lang, target, source, first, broken, correct):
    calls = install(monkeypatch, [[first + '\n\n' + broken], [correct.replace('LA-27', '[[LSREF_A]]')]])
    assert ai.translate_segments(segments([source]), target, source_lang) == segments([first + '\n\n' + correct])
    assert len(calls) == 2
    assert calls[1]['messages'][1]['content'] == source.split('\n\n')[1].replace('LA-27', '[[LSREF_A]]')
    assert 'not JSON' in calls[1]['messages'][0]['content'] or 'όχι JSON' in calls[1]['messages'][0]['content']
    assert 'Audio-transcription terminology' not in calls[1]['messages'][0]['content']
    assert 'Preserve every numeric value' in calls[1]['messages'][0]['content']
    assert calls[1]['response_schema']['properties']['translations']['maxItems'] == 1


@pytest.mark.parametrize('replacement,reason', [('16:30', 'original text unchanged'), ('1:30 PM', 'numeric value')])
def test_isolated_recovery_checks_exact_paragraph_before_join(monkeypatch, replacement, reason):
    first = 'Η αίθουσα είναι έτοιμη.'
    paragraph = 'The final decision concerned folder LA-27. It would remain private until Sofia explicitly approved its release. If she did not respond, the team would postpone publication rather than interpret silence as agreement. The last review session would begin at 16:30, and Maria would bring the yellow box. The meeting ended without approval to publish any additional interviews.'
    initial = 'Η τελική απόφαση αφορά τον φάκελο LA-27. Η Σοφία θα εγκρίνει τη δημοσίευση. Η τελευταία συνάντηση θα αρχίσει στις 16:30 και η Μαρία θα φέρει το κόκκινο κουτί.'
    calls = install(monkeypatch, [[first + '\n\n' + initial], [paragraph.replace('16:30', replacement).replace('LA-27', '[[LSREF_A]]')]])
    with pytest.raises(ai.EnhancementError, match=reason):
        ai.translate_segments(segments(['The room is ready.\n\n' + paragraph]), 'el', 'en')
    assert len(calls) == 2


@pytest.mark.parametrize('placeholder', ['Σύντομη πραγματολογική σύνοψη', '  ΣΥΝΤΟΜΗ ΠΡΑΓΜΑΤΟΛΟΓΙΚΗ ΣΥΝΟΨΗ! ', 'Σύντομη πραγματολογική σύνοψη.', 'A concise factual summary'])
def test_generic_summary_label_is_not_factual_content(placeholder):
    # The first phrase was the complete summary in actual artifact 15856504655.
    with pytest.raises(ai.EnhancementError, match='instruction placeholder'):
        ai._summary_result({'summary': placeholder, 'key_points': ['Η Μαρία ενέκρινε τη συνάντηση.']}, [])


def test_literal_phrase_in_fact_remains_acceptable():
    text = 'Η Μαρία ζήτησε σύντομη πραγματολογική σύνοψη της συνάντησης.'
    assert ai._summary_result({'summary': text, 'key_points': [text]}, [])['summary'] == text
    assert 'σύντομη πραγματολογική σύνοψη' not in ai._greek_synthesis_prompt(has_closing_source=True, has_speakers=True)
