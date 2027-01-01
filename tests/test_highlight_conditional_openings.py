"""Keep explicit conditional qualifications attached to the source claim."""
from copy import deepcopy
import math

import pytest
import source_highlights as h


CONDITIONS = [
    'As long as the inspector signs the certificate.',
    'So long as the inspector signs the certificate.',
    'On condition that the inspector signs the certificate.',
    'On the condition that the inspector signs the certificate.',
    'Subject to written consent from the owner.',
    'Με την προϋπόθεση να υπογράψει ο επιθεωρητής.',
    'Υπό την προϋπόθεση να υπογράψει ο επιθεωρητής.',
    'Αρκεί να υπογράψει ο επιθεωρητής.',
]


def segments(texts):
    return [dict(start=i * 5, end=i * 5 + 2, text=t) for i, t in enumerate(texts)]


@pytest.mark.parametrize('condition', CONDITIONS)
def test_condition_stays_with_decision_under_competing_budget(condition):
    texts = ['agenda ' * 850 + ' .',
             'Final decision: approved delivery of the equipment.',
             '[applause]', condition, 'routine ' * 850 + ' .']
    for n in range(10):
        texts.extend([f'Correction {n}: do not approve delivery unless permission is granted. '
                      + 'context ' * 600 + '.', 'discussion ' * 850 + '.'])
    source = segments(texts)
    original = deepcopy(source)
    result = h.select_highlights(source)
    h.validate_highlights(result, source)
    assert source == original
    assert any({1, 2, 3} <= set(e['segment_indices']) for e in result['excerpts'])
    assert (1, 3) in h._passages(source)
    budget = min(h.MAX_EXCERPT_BYTES, max(3000, math.ceil(
        sum(len(s['text'].encode('utf-8')) for s in source) * .4)))
    assert sum(len(e['text'].encode('utf-8')) for e in result['excerpts']) <= budget
    assert h.WHOLE_NOTICE not in result['warnings']


@pytest.mark.parametrize('prefix,rest', [
    ('[music] As long', 'as the inspector signs.'),
    ('[μουσική] Με την', 'προϋπόθεση να υπογράψει.'),
    ('[noise] On the condition', 'that the owner signs.'),
])
def test_split_conditional_opening_and_literal_caption(prefix, rest):
    source = segments(['The equipment will be delivered.', prefix, rest])
    source[2]['start'] = 7.5
    source[2]['end'] = 9
    assert h._passages(source) == [(0, 2)]
    assert h._excerpt(source, 0, 2)['text'] == '\n'.join(s['text'] for s in source)


@pytest.mark.parametrize('text', [
    'As long journeys go, it was pleasant.',
    'Subject matter is discussed separately.',
    'On condition monitoring, the engineer gave a report.',
    'Με την ομάδα συζητήσαμε το σχέδιο.',
    'Αρκεί ο χρόνος για την απογραφή;',
])
def test_partial_opening_does_not_merge_independent_topic(text):
    assert h._passages(segments(['The earlier item is complete.', text])) == [(0, 0), (1, 1)]
