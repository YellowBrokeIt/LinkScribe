"""Repeated Greek subject spelling: recorded development output and ambiguity controls."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_clipped_satoshi_unit import install, segments, settings

SOURCE = ['Ο Νίκος έστειλε το κείμενο στην Ελένη, όχι στην Έλενα.',
          'Η Ελένη είναι η μεταφράστρια. Ο Νίκος κάνει την ηχογράφηση και η Έλενα ελέγχει τους υπότιτλους.']
ACTUAL = ['Nick sent the text to Eleni, not to Elena.',
          'Eleni is the translator. Nick does the recording and Elena checks the subtitles.']
EXPECTED = [s.replace('Nick', 'Nikos') for s in ACTUAL]


def test_recorded_projection_and_metadata():
    before, after = segments(SOURCE), segments(ACTUAL)
    snapshot = deepcopy((before, after))
    assert ai._translation_result(before, after, 'el', 'en') == segments(EXPECTED)
    assert (before, after) == snapshot


def test_recorded_name_marker_recovery(monkeypatch):
    before = segments(SOURCE)
    snapshot = deepcopy(before)
    calls, controls = install(monkeypatch, [
        ['Nick sent the text to Elena, not to Elena.',
         'Elena is the translator. Nick does the audio recording and Elena checks the subtitles.'],
        ['Nick sent the text to [[LSNAME_A]], not to [[LSNAME_B]].',
         '[[LSNAME_C]] is the translator. Nick does the recording and [[LSNAME_D]] checks the subtitles.'],
    ])
    assert ai.translate_segments(before, 'en', 'el') == segments(EXPECTED)
    assert before == snapshot and len(calls) == 2 and len(controls) == 1
    assert '[[LSNAME_A]]' in calls[1]['messages'][1]['content']


@pytest.mark.parametrize('before,after', [
    (SOURCE[:1], ACTUAL[:1]),
    (SOURCE, EXPECTED),
    (SOURCE, [ACTUAL[0], ACTUAL[1].replace('Nick', 'Nicos')]),
    (SOURCE + ['Ο Νικόλαος ήρθε.'], ACTUAL + ['Nicholas arrived.']),
    (SOURCE + ['Το όνομα Nick εμφανίστηκε.'], ACTUAL + ['The name Nick appeared.']),
    (SOURCE + ['Ο Nicholas έφυγε.'], ACTUAL + ['Nicholas left.']),
    (SOURCE, [ACTUAL[0], ACTUAL[1] + ' Nicholas left.']),
    (SOURCE + ['Νίκος έφυγε.'], ACTUAL + ['Nick left.']),
    (SOURCE + ['Η Νίκη έφυγε.'], ACTUAL + ['Niki left.']),
    (SOURCE, [ACTUAL[0], ACTUAL[1].replace('Nick', 'He')]),
    (SOURCE, [ACTUAL[0], ACTUAL[1].replace('Nick', 'Nick Smith')]),
    (SOURCE, [ACTUAL[0], ACTUAL[1].replace('Nick', 'Nick@example.com')]),
    (SOURCE, [ACTUAL[0], ACTUAL[1].replace('Nick', 'Nick.txt')]),
    (SOURCE, [ACTUAL[0], ACTUAL[1].replace('Nick', "Nick's friend")]),
    (SOURCE, [ACTUAL[0], 'Nick does the recording. Eleni is the translator and Elena checks the subtitles.']),
    (SOURCE, [ACTUAL[0], ACTUAL[1].replace('. Nick', ' and Nick')]),
    (SOURCE, [ACTUAL[0], ACTUAL[1].replace('Nick', 'Nick and Nick')]),
    (SOURCE, [ACTUAL[0], ACTUAL[1].replace('Nick', 'nick')]),
    ([SOURCE[0], '«' + SOURCE[1] + '»'], ACTUAL),
    (SOURCE, [ACTUAL[0], '“' + ACTUAL[1] + '”']),
    ([SOURCE[0], "'" + SOURCE[1] + "'"], ACTUAL),
    (SOURCE, [ACTUAL[0], ACTUAL[1].replace('. Nick', '.\nNick')]),
    (SOURCE, ACTUAL[:1]),
])
def test_ambiguous_names_remain_unchanged(before, after):
    inputs, outputs = segments(before), segments(after)
    snapshot = deepcopy((inputs, outputs))
    assert ai._restore_repeated_nikos(inputs, outputs) == outputs
    assert (inputs, outputs) == snapshot


def test_mixed_canonical_and_nickname_are_consistent():
    outputs = segments([EXPECTED[0], ACTUAL[1]])
    assert ai._restore_repeated_nikos(segments(SOURCE), outputs) == segments(EXPECTED)
