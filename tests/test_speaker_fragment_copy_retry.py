"""Experimental raw-line retry for the actual combined run's fragment pattern."""
from copy import deepcopy
import json

import pytest
import enhancements as ai
from test_combined_echo_worker_replay import SOURCE
from test_translation_reference_recovery import install

# Synthetic recovery outputs, used only to test mapping and admission.
RECOVERY = [
    'Υπάρχει', 'δεν υπάρχει κίνδυνος οι σύγχρονοι σχολιαστές του Τιμαίου να πέσουν στις παραδοξότητες',
    'των Νεοπλατωνικών.', 'Ο Τζακ θα γινόταν ο ευτυχισμένος σύζυγος της Εύας',
    'και', 'θα παρέμενε ανάμεσα', 'στα', 'βιαστικά καθήκοντα του', 'ανυπόμονου κόσμου.',
    'Σήμερα,', 'εμείς', 'γνωρίζουμε καλά ότι ένας αρχαίος φιλόσοφος πρέπει να ερμηνεύεται',
    'από τον ίδιο και', 'από...', 'Κύριε Νέβερμπεντ', 'άρχισε',
    'ο καπετάνιος, και παρατήρησα ότι μέχρι εκείνη τη στιγμή', 'αυτός',
    'συνήθως προσφωνούσε', 'εμένα ως', 'πρόεδρο.',
]


def test_retained_fragment_pattern_retries_raw_and_preserves_every_turn(monkeypatch):
    source = deepcopy(SOURCE)
    before = deepcopy(source)
    copied = [row['text'] for row in source[:12]]
    calls = install(monkeypatch, [copied, RECOVERY[:12], RECOVERY[12:]])
    translated = ai.translate_segments(source, 'el', 'en')
    assert source == before
    assert translated == [{**row, 'text': text} for row, text in zip(source, RECOVERY)]
    assert len(calls) == 3
    assert 'JSON input:' in calls[0]['messages'][1]['content']
    assert calls[1]['messages'][1]['content'] == '\n'.join(copied)
    assert calls[1]['response_schema'] == calls[0]['response_schema']
    assert '12 γραμμές' in calls[1]['messages'][0]['content']
    assert 'JSON input:' in calls[2]['messages'][1]['content']


def test_repeated_copy_still_fails_after_one_retry(monkeypatch):
    copied = [row['text'] for row in SOURCE[:12]]
    calls = install(monkeypatch, [copied, copied])
    source = deepcopy(SOURCE)
    with pytest.raises(ai.EnhancementError, match='original text unchanged'):
        ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 2 and source == SOURCE
    assert calls[1]['messages'][1]['content'] == '\n'.join(copied)


@pytest.mark.parametrize('change', ['no-speakers', 'no-unknown', 'multiple-lines'])
def test_ambiguous_line_or_speaker_context_keeps_original_json_retry(monkeypatch, change):
    source = deepcopy(SOURCE[:12])
    if change == 'no-speakers':
        for row in source:
            row.pop('speaker')
    elif change == 'no-unknown':
        for row in source:
            row['speaker'] = 'Speaker 1'
    else:
        source[1]['text'] += '\nFurther source text.'
    copied = [row['text'] for row in source]
    calls = install(monkeypatch, [copied, copied])
    with pytest.raises(ai.EnhancementError, match='original text unchanged'):
        ai.translate_segments(source, 'el', 'en')
    assert len(calls) == 2
    assert 'JSON input:' in calls[1]['messages'][1]['content']
    assert calls[1]['messages'][1] == calls[0]['messages'][1]
