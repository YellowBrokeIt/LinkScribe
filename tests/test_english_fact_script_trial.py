"""Isolated English-only grammar experiment; never a production language policy."""
import argparse
import json
from pathlib import Path
import re
from unittest.mock import patch

import enhancements as e
import evaluate_summary_quality as qa
import probe_english_fact_full as trial
import pytest

# This owned English fixture contains ASCII, curly apostrophes and euro signs.
# Retain common English punctuation, currencies and Latin names, but do not
# allow arbitrary scripts in constrained fact tokens. This is intentionally
# not suitable for mixed-script sources. No production script guard is removed.
TOKEN = r"""[-A-Za-z0-9À-ÖØ-öø-ÿĀ-ɏḀ-ỿ€£$%.,!?'"’‘“”():/&+@#–—]+"""
PATTERN = '^' + TOKEN + '( ' + TOKEN + '){0,15}[.!?]$'
PRIOR_ARTIFACT = 16526048008
PRIOR_PROBE_SHA = 'b4a426210479450528d13fbc7774f7d9295c81519021e3b7d2689178cf9d62d1'

# Verbatim constrained map output from the failed full trial, not synthetic.
ACTUAL = [
    ['Volunteers count game pieces when accepting and returning loans to verify contents.',
     'Harun will inspect room before publishing access details without guaranteeing mobility aids fit.',
     'Celeste has six confirmed offers and four expressions of interest for volunteer rota.'],
    ["Volunteers must ask permission before taking visitor's cards or moving pieces on behalf of the player.",
     'Draft registration form requests preferred arrival period and optional contact address, not age, employer, or personalstory.',
     'Photographs of game layouts may be used, but recognizable visitors require separate permission check.'],
    ['No entry fee, visitors bring own refreshments, no door donation, future fundraising needs separate announcement and会计.',
     'East Hall unavailable due to floor panel check, building not closed, fallback plan for West Hall,尚未confirmed.',
     'Storage cupboard has folding signs and display stands, borrowable if clean undamaged, not prizes, label items.'],
]
TITLES = ['Event Preparation', 'Event Registration and Permissions', 'Event Planning Constraints']


def event(notes, title):
    return {'phase': 'map', 'request': {'format': qa.expected_english_fact_schema('map'),
            'options': {'num_predict': 384}, 'messages': [
                {'role': 'system', 'content': qa.expected_english_fact_prompt('map')},
                {'role': 'user', 'content': 'Fixture excerpt'}]},
            'response_json': {'done': True, 'done_reason': 'stop', 'message': {'content':
                json.dumps({'notes': notes, 'chapter_title': title}, ensure_ascii=False)}},
            'response_evidence_available': True}


def test_captured_maps_show_exact_gap():
    assert all(trial.bounded(notes) for notes in ACTUAL)
    original_schema = e._english_fact_note_schema
    with patch.object(trial, 'PATTERN', PATTERN), trial.candidate():
        for notes, title in zip(ACTUAL[:2], TITLES[:2]):
            assert trial.bounded(notes)
            assert e._english_fact_note({'notes': notes, 'chapter_title': title}, include_chapter=True)['notes'] == ' '.join(notes)
            qa.observed_english_fact_note(event(notes, title))
        assert not trial.bounded(ACTUAL[2])
        with pytest.raises(e.EnhancementError):
            e._english_fact_note({'notes': ACTUAL[2], 'chapter_title': TITLES[2]}, include_chapter=True)
        with pytest.raises(ValueError):
            qa.observed_english_fact_note(event(ACTUAL[2], TITLES[2]))
    assert e._english_fact_note_schema is original_schema


@pytest.mark.parametrize('bad', ['New 会计.', '尚未confirmed.', 'A Καλημέρα.', 'A тест.', 'A سلام.',
                                'Two facts; joined.', 'one\ntwo.', 'word ' * 16 + 'end.', 'x' * 137 + '.'])
def test_script_and_existing_bounds(bad):
    with patch.object(trial, 'PATTERN', PATTERN), trial.candidate():
        assert not trial.bounded([bad])
        with pytest.raises(e.EnhancementError):
            e._english_fact_note({'notes': [bad]}, include_chapter=False)


@pytest.mark.parametrize('fact', ['The €146.20 estimate was not accepted.', 'Nadia’s plan remains provisional.',
                                 'José and Zoë checked the venue.', '14 September — not confirmed.',
                                 'The 36-person limit was provisional.', 'The quote was “not accepted”.'])
def test_english_punctuation_amounts_names(fact):
    with patch.object(trial, 'PATTERN', PATTERN), trial.candidate():
        assert trial.bounded([fact])
        assert e._english_fact_note({'notes': [fact]}, include_chapter=False)['notes'] == fact


def test_fixture_and_unchanged_schema_contract():
    case = next(c for c in json.loads(trial.CORPUS.read_text())['cases'] if c['id'] == trial.CASE)
    chars = {c for s in case['segments'] for c in s['text'] if ord(c) > 127}
    assert chars == {'’', '€'} and all(re.fullmatch(TOKEN, c) for c in chars)
    before = e._english_fact_note_schema(include_chapter=True)
    with patch.object(trial, 'PATTERN', PATTERN), trial.candidate():
        after = e._english_fact_note_schema(include_chapter=True)
        assert after == qa.expected_english_fact_schema('map')
        assert after['properties']['notes']['items'].pop('pattern') == PATTERN
        before['properties']['notes']['items'].pop('pattern')
        assert before == after


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    if trial.digest(Path(trial.__file__)) != PRIOR_PROBE_SHA:
        raise ValueError('Previous exact trial source changed.')
    before = trial.digest(Path(__file__))
    with patch.object(trial, 'PATTERN', PATTERN):
        status = trial.main(['--output', str(args.output)])
    report = json.loads(args.output.read_text())
    after = trial.digest(Path(__file__))
    report['english_script_trial'] = {'previous_failed_full_artifact': PRIOR_ARTIFACT,
        'pattern': PATTERN, 'source_before': before, 'source_after': after,
        'scope': 'owned English fixture only; no mixed-script or semantic approval',
        'production_default_changed': False}
    qa.checkpoint(args.output, report)
    return 0 if status == 0 and before == after else 1


if __name__ == '__main__':
    raise SystemExit(main())
