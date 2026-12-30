"""Captured native marker corruption; deterministic grammar and recovery checks."""
from copy import deepcopy
import re

import enhancements as ai
import pytest
from test_translation_clipped_satoshi_unit import SOURCE, REFERENCE, segments, install, settings
from test_translation_duplicate_satoshi_contrast import OBSERVED, RECOVERED

# Actual second reply: native artifact 16780906692, dev-en-el-bitcoin-amounts.
CORRUPTED = ('Η απόδειξη δείχνει [[LSAMT_A]] για 2 προϊόντα. '
             'Η αποχώρηση είναι [[LSAM:LSAMT_B]], όχι [[LSAMT_C]].')


def test_exact_marker_corruption_is_excluded_before_generation(monkeypatch):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls, controls = install(monkeypatch, [OBSERVED, [RECOVERED]])
    assert ai.translate_segments(original, 'el', 'en') == segments([REFERENCE, OBSERVED[1].replace('Βιτκοιν', 'Bitcoin')])
    assert original == before and len(calls) == 2 and controls
    items = calls[1]['format']['properties']['translations']['items']
    pattern = items['pattern']
    assert re.fullmatch(pattern, RECOVERED)
    assert re.fullmatch(pattern, RECOVERED.replace('2 είδη', '2 είδη\n'))
    for wrong in (CORRUPTED, RECOVERED.replace('[[LSAMT_B]]', ''),
                  RECOVERED.replace('[[LSAMT_B]]', '[[LSAMT_C]]'),
                  RECOVERED + ' [[LSAMT_C]]', RECOVERED + ' [unknown]',
                  RECOVERED.replace('[[LSAMT_A]]', '[[LSAMT_X]]'),
                  RECOVERED.replace('[[LSAMT_A]]', '[[LSAMT_B]]', 1)):
        assert not re.fullmatch(pattern, wrong)
    assert calls[0]['format']['properties']['translations']['items'] == {'type': 'string'}
    assert calls[1]['options'] == calls[0]['options']


@pytest.mark.parametrize('bad', [CORRUPTED, RECOVERED.replace('μεταφορά', 'αποχώρηση'),
                                RECOVERED.replace('2 είδη', '3 είδη')])
def test_schema_ignoring_backend_still_rejects_bad_native_text(monkeypatch, bad):
    original = segments(SOURCE)
    before = deepcopy(original)
    calls, controls = install(monkeypatch, [OBSERVED, [bad]])
    with pytest.raises(ai.EnhancementError, match='recovery failed'):
        ai.translate_segments(original, 'el', 'en')
    assert original == before and len(calls) == 2 and controls


def test_original_brackets_keep_prior_unconstrained_retry(monkeypatch):
    core = SOURCE[0] + ' [note]'
    calls, _ = install(monkeypatch, [[RECOVERED + ' [σημείωση]']])
    restored = ai._retry_clipped_satoshi_unit(core, 'en', 'el', '', protect_amounts=True)
    assert restored == REFERENCE + ' [σημείωση]'
    assert calls[0]['format']['properties']['translations']['items'] == {'type': 'string'}
