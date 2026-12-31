"""Punctuation-only ASR cues cannot replace a dependent passage's antecedent."""
from copy import deepcopy

import pytest
import source_highlights as h


def segments(texts):
    return [dict(start=i * 5, end=i * 5 + 2, text=t) for i, t in enumerate(texts)]


@pytest.mark.parametrize('bridge', ['...', '…', ' ', '', '!?', '—'])
@pytest.mark.parametrize('antecedent,dependent,language', [
    ('The draft budget was 900 euros.',
     'But the approved budget is only 90 euros, not 900 euros, and must be withdrawn unless approved.', 'en'),
    ('Τρία κιβώτια πέρασαν τον έλεγχο.',
     'Άλλα δύο δεν πρέπει να παραδοθούν αν δεν επισκευαστούν.', 'el'),
])
def test_bridge_retains_complete_source_group(bridge, antecedent, dependent, language):
    source = segments(['Routine archive details. ' * 180, antecedent, bridge, dependent,
                       'Routine office paperwork. ' * 180, 'Archive inventories. ' * 100])
    original = deepcopy(source)
    assert (1, 3) in h._passages(source)
    result = h.select_highlights(source, language)
    h.validate_highlights(result, source)
    assert any(e['segment_indices'] == [1, 2, 3] and
               e['text'] == '\n'.join([antecedent, bridge, dependent]) for e in result['excerpts'])
    assert source == original


@pytest.mark.parametrize('bridge', ['...', '…', ' ', '', '!?', '—'])
def test_greek_colon_correction_after_unspoken_prefix(bridge):
    source = segments(['[Music]', bridge, 'Διορθώνω: δεν εγκρίθηκε.'])
    assert h._depends_on_previous(source, 0, 2)


@pytest.mark.parametrize('middle', ['[operator speaks]', '123', 'New information.'])
def test_literal_words_and_numbers_are_not_bridges(middle):
    source = segments(['Earlier unrelated speech.', middle, 'Correction: the amount is 90 euros.'])
    assert h._passages(source) == [(0, 0), (1, 2)]


def test_independent_topic_not_merged_across_punctuation():
    source = segments(['Earlier unrelated speech.', '...', 'Independent new topic.'])
    assert h._passages(source) == [(0, 0), (1, 1), (2, 2)]
