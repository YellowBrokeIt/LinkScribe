"""Captured approval/nonresponse actor corruption; only source-proven repair."""
from copy import deepcopy
import hashlib
import json
from pathlib import Path

import enhancements as ai
import pytest
from test_translation_near_copy import install, segments

FIXTURES = Path(__file__).parent / 'fixtures'
CAPTURE = json.loads((FIXTURES / 'approval_nonresponse_20261217.json').read_text(encoding='utf-8'))
CASE = next(c for c in json.loads((FIXTURES / 'translation_quality_cases.json').read_text(encoding='utf-8'))['cases']
            if c['id'] == CAPTURE['case_id'])
SOURCE = CASE['segments'][0]['text']
OBSERVED = CAPTURE['projected_before']
CORE = SOURCE.split('\n\n')[-1]
BEFORE = OBSERVED.split('\n\n')[-1]


def corrected(text, name='Eleni'):
    return text.replace('If it did not respond', f'If {name} did not respond').replace(
        'they would not consider silence as acceptance', f"they would not consider {name}'s silence as acceptance")


def projected(text):
    # The final projection also restores the independently source-bound name.
    return corrected(text).replace('Stauros', 'Stavros').replace('Staurus', 'Stavros')


def test_actual_full_replay_repairs_person_after_marker_restoration(monkeypatch):
    assert hashlib.sha256(SOURCE.encode()).hexdigest() == CAPTURE['source_sha256']
    assert hashlib.sha256(OBSERVED.encode()).hexdigest() == CAPTURE['projected_sha256']
    source = deepcopy(CASE['segments'])
    before = deepcopy(source)
    calls = install(monkeypatch, CAPTURE['replies'])
    result = ai.translate_segments(source, 'en', 'el')
    assert source == before and result == [{**source[0], 'text': projected(OBSERVED)}]
    assert len(calls) == 7
    assert '[[LSREF_A]]' in calls[-1]['messages'][-1]['content']
    assert '[[LSNAME_A]]' in calls[-1]['messages'][-1]['content']
    assert '[[LSDAY_A]]' in calls[-3]['messages'][-1]['content']
    assert '[[LS' not in result[0]['text']


def test_actual_projection_preserves_other_bytes_and_inputs():
    source, result = segments(SOURCE), segments(OBSERVED)
    before = deepcopy((source, result))
    assert ai._translation_result(source, result, 'el', 'en') == segments(projected(OBSERVED))
    assert (source, result) == before
    assert ai._restore_approval_nonresponse(CORE, corrected(BEFORE)) == corrected(BEFORE)


@pytest.mark.parametrize('person,article,possessive,english', [
    ('Νίκος', 'ο', 'του', 'Nikos'), ('Άννα', 'η', 'της', 'Anna'), ('Ελένη', 'η', 'της', 'Helen'),
])
def test_other_explicit_named_approvers_and_active_approval(person, article, possessive, english):
    source = CORE.replace('η Ελένη.', f'{article} {person}.').replace('σιωπή της', f'σιωπή {possessive}')
    target = BEFORE.replace('it is approved by Eleni', f'{english} approved it')
    assert ai._restore_approval_nonresponse(source, target) == corrected(target, english)


def test_explicit_possessive_is_not_left_inanimate():
    assert ai._restore_approval_nonresponse(CORE, BEFORE.replace('consider silence', 'consider its silence')) == corrected(BEFORE)


@pytest.mark.parametrize('source,target', [
    (CORE.replace('η καταχώριση B-19', 'η συσκευή'), BEFORE),
    (CORE.replace('την εγκρίνει', 'το εγκρίνει'), BEFORE),
    (CORE.replace('σιωπή της', 'σιωπή του'), BEFORE),
    (CORE.replace('σιωπή της', 'σιωπή'), BEFORE),
    (CORE.replace('Αν δεν απαντούσε', 'Αν το σύστημα δεν απαντούσε'), BEFORE),
    (CORE.replace('η Ελένη.', 'η Ελένη ή η Άννα.'), BEFORE),
    ('«' + CORE + '»', BEFORE),
    (CORE, '"' + BEFORE + '"'),
    (CORE, BEFORE.replace('approved by Eleni', 'approved by Elena')),
    (CORE, BEFORE.replace('approved by Eleni', 'approved by eleni')),
    (CORE, BEFORE.replace('entry B-19', 'device B-19')),
    (CORE, BEFORE.replace('If it did not respond', 'If she did not respond')),
    (CORE, BEFORE.replace('If it did not respond', 'If they did not respond')),
    (CORE, BEFORE.replace('silence as acceptance', 'silence as permission')),
    (CORE, BEFORE + '\n\nAn unrelated paragraph.'),
    (CORE + ' ' + CORE, BEFORE),
    (CORE, BEFORE + ' ' + BEFORE),
])
def test_ambiguous_or_unrelated_projections_not_rewritten(source, target):
    assert ai._restore_approval_nonresponse(source, target) == target


def test_paragraph_boundaries_and_correct_unrelated_it_preserved():
    source = 'Η συσκευή δεν απάντησε.\r\n \r\n' + CORE
    target = 'It did not respond.\r\n \r\n' + BEFORE
    assert ai._restore_approval_nonresponse(source, target) == 'It did not respond.\r\n \r\n' + corrected(BEFORE)


def test_numeric_and_identity_guards_still_run_on_corrected_projection():
    with pytest.raises(ai.EnhancementError, match='numeric value'):
        ai._translation_result(segments(CORE), segments(BEFORE.replace('18:45', '18:54')), 'el', 'en')
    with pytest.raises(ai.EnhancementError, match='substituted a different Greek personal name'):
        ai._translation_result(segments(CORE), segments(BEFORE.replace('Eleni', 'Elena')), 'el', 'en')
