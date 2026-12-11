"""Actual f8b61f9 clipped notes and independent word-grammar controls."""
import re
import pytest
import enhancements as e
import probe_english_fact_budget as trial

ACTUAL = {'notes': [
    'Nadia proposed using East Hall on 14 September for 36 visitors, but the building manager had not confirmed the room or date.',
    'Harun handles venue checks, Erin manages the budget with receipts, and Celeste reviews volunteer instructions; borrowed games must be rep.',
    'The club set a €180 spending limit, with a preliminary estimate of €146.20 unaccepted and no payments made; Erin requires approval for额外p.',
], 'chapter_title': 'Community Board-Game Day Planning'}


def test_actual_cap_forced_punctuation_rejected_even_without_foreign_script():
    assert [len(x) for x in ACTUAL['notes']] == [124, 138, 138]
    fields = {**ACTUAL, 'notes': ACTUAL['notes'][:2]}
    text, _ = trial.request_contract()
    e._check_summary_scripts(text, fields)
    # Production accepts this stripped-down historical fragment; the complete
    # actual reply is rejected by the existing script check. Trial refuses it.
    assert e._english_fact_note(fields, include_chapter=True)['notes'].endswith('rep.')
    with pytest.raises(e.EnhancementError, match='Word-bounded'):
        trial.validate(text, fields)


def test_actual_bad_reply_rejected_by_trial():
    text, _ = trial.request_contract()
    with pytest.raises(e.EnhancementError):
        trial.validate(text, ACTUAL)


@pytest.mark.parametrize('fact', ['Erin would manage the budget.', 'The €146.20 estimate was not accepted.',
                                   'Nadia proposed 36 places; approval remained pending.'])
def test_word_grammar(fact):
    assert bool(re.fullmatch(trial.PATTERN, fact)) == (';' not in fact)


def test_trial_rejects_long_or_joined_facts_and_preserves_numbers():
    text, schema = trial.request_contract()
    item = schema['properties']['notes']['items']
    assert item['maxLength'] == 138 and item['pattern'] == trial.PATTERN
    fields = {'notes': ['East Hall and 36 places remained provisional.',
                       'The €180 limit was approved but the €146.20 estimate was not accepted.'],
              'chapter_title': 'Provisional arrangements'}
    assert trial.validate(text, fields)['notes'] == ' '.join(fields['notes'])
    for fact in ['word ' * 16 + 'end.', 'Two facts; joined.', 'one\ntwo.']:
        with pytest.raises(e.EnhancementError):
            trial.validate(text, {**fields, 'notes': [fact]})
