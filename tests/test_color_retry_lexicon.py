"""Bounded lexical guidance for retained actual color substitution failures."""
import pytest
import enhancements as ai
from test_translation_reference_recovery import install, segments
from test_translation_color_objects import SOURCE, ACTUAL, GOOD


def test_lexicon_direct_scope():
    hint = ai._color_retry_lexicon([SOURCE[0]], 'en', 'el')
    assert 'blue cable = μπλε καλώδιο' in hint
    assert 'red folder = κόκκινος φάκελος' in hint
    assert 'microphone' not in hint and 'Elena' not in hint
    assert 'inflect' in hint


def test_lexicon_reverse_and_ambiguous_pairs():
    hint = ai._color_retry_lexicon(['Το κόκκινο κουτί και η μαύρη τσάντα.',
                                   'μπλε και πράσινα καλώδια'], 'el', 'en')
    assert 'κόκκινο κουτί = red box' in hint
    assert 'μαύρη τσάντα = black bag' in hint
    assert 'cable' not in hint
    assert 'white car = άσπρο αυτοκίνητο' in ai._color_retry_lexicon(['white car'], 'en', 'el')
    assert not ai._color_retry_lexicon(['red box', 'blue box'], 'en', 'el')
    assert not ai._color_retry_lexicon(['red box'], None, 'el')
    assert not ai._color_retry_lexicon(['red box, blue cable, black bag, white car, green pen, yellow book, red shirt'], 'en', 'el')


def test_retained_actual_retry_still_rejected(monkeypatch):
    # Artifact 15825583959: the retry changed the red folder to green as well.
    calls = install(monkeypatch, [ACTUAL, ['Ελένα βρήκε ένα πράσινο φάκελο, ένα πράσινο καλώδιο και ένα μικρό μικροφώνιο.']])
    with pytest.raises(ai.EnhancementError, match='object color'):
        ai.translate_segments(segments(SOURCE), 'el', 'en')
    assert len(calls) == 2
    # Contrasting explicit object colors now receive guidance on both calls.
    # The retained wrong responses must still be rejected after the single retry.
    for call in calls:
        assert 'blue cable = μπλε καλώδιο' in call['messages'][0]['content']
        assert 'red folder = κόκκινος φάκελος' in call['messages'][0]['content']


def test_corrected_reply_and_other_entries_preserved(monkeypatch):
    calls = install(monkeypatch, [ACTUAL, [GOOD[0]]])
    assert ai.translate_segments(segments(SOURCE), 'el', 'en') == segments(GOOD)
    assert len(calls) == 2
    assert 'blue cable = μπλε καλώδιο' in calls[1]['messages'][0]['content']
    assert SOURCE[1] not in calls[1]['messages'][1]['content']


def test_isolated_paragraph_retry_uses_lexical_anchor(monkeypatch):
    text = 'The room is ready.\n\nMaria brings the yellow box LA-27 at 16:30.'
    first = 'Η αίθουσα είναι έτοιμη.'
    bad = 'Η Μαρία φέρνει το κόκκινο κουτί LA-27 στις 16:30.'
    calls = install(monkeypatch, [[first + '\n\n' + bad], [bad.replace('LA-27', '[[LSREF_A]]')]])
    with pytest.raises(ai.EnhancementError, match='object color'):
        ai.translate_segments(segments([text]), 'el', 'en')
    assert len(calls) == 2
    assert 'yellow box = κίτρινο κουτί' in calls[1]['messages'][0]['content']
    assert 'The room is ready' not in calls[1]['messages'][1]['content']
    assert 'Maria brings the yellow box' in calls[1]['messages'][1]['content']
    assert calls[1]['response_schema']['properties']['translations']['minItems'] == 1
