"""Conservative source/paragraph-bound name consistency, not general transliteration."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_clipped_satoshi_unit import install, segments, settings


@pytest.mark.parametrize('before,after,expected', [
    ('Ο Σταύρος ήρθε. Ο Σταύρος μίλησε.', 'Stauros arrived. Stavros spoke.', 'Stavros arrived. Stavros spoke.'),
    ('Ο Σταύρος ήρθε.\n\nΟ Σταύρος μίλησε.', 'Staurus arrived.\n\nStavros spoke.', 'Stavros arrived.\n\nStavros spoke.'),
    ('Ο Σταύρος ήρθε. Ο Σταύρος μίλησε.', 'Stavros arrived. Stavros spoke.', None),
    ('Ο Σταύρος ήρθε. Ο Σταύρος μίλησε.', 'Stauros arrived. Staurus spoke.', None),
    ('Ο Σταύρος ήρθε. Ο Σταύρος μίλησε.', 'Stauros arrived. He spoke.', None),
    ('Ο Σταύρος ήρθε. Ο Σταύρος μίλησε.', 'Stauros arrived. Stavros and Staurus spoke.', None),
    ('Ο Σταύρος ήρθε. Σταύρος μίλησε.', 'Stauros arrived. Stavros spoke.', None),
    ('Ο Σταύρος ήρθε. Ο Σταύρος μίλησε στον Σταύρο.', 'Stauros arrived. Stavros spoke to Stavro.', None),
    ('Ο Σταύρος ήρθε. Ο Σταύρος μίλησε με Staurus.', 'Stauros arrived. Stavros spoke with Staurus.', None),
    ('Ο Σταύρος ήρθε. Ο Σταύρος μίλησε. Ο σταυρός έπεσε.', 'Stauros arrived. Stavros spoke. The cross fell.', None),
    ('Ο Σταύρος ήρθε.\n\nΟ Σταύρος μίλησε.', 'Stauros arrived and Stavros spoke.\n\nThen left.', None),
    ('Ο Σταύρος ήρθε.\n\nΟ Σταύρος μίλησε.', 'Stauros arrived. Stavros spoke.', None),
    ('Ο Σταύρος ήρθε. «Ο Σταύρος μίλησε».', 'Stauros arrived. “Stavros spoke”.', None),
    ("Ο Σταύρος ήρθε. 'Ο Σταύρος μίλησε'.", 'Stauros arrived. Stavros spoke.', None),
    ('Ο Σταύρος ήρθε. Ο Σταύρος μίλησε.', 'Stauros.txt arrived. Stavros spoke.', None),
    ('Ο Σταύρος ήρθε. Ο Σταύρος μίλησε.', 'Stauros@example.org arrived. Stavros spoke.', None),
    ('Ο Σταύρος ήρθε. Ο Σταύρος μίλησε.', 'Stauros arrived. Stavros spoke to Stavro.', None),
])
def test_source_and_target_alignment(before, after, expected):
    assert ai._restore_repeated_stavros(before, after) == (after if expected is None else expected)


def test_projection_preserves_original_and_metadata(monkeypatch):
    source = segments(['Ο Σταύρος ήρθε. Ο Σταύρος μίλησε.'])
    original = deepcopy(source)
    observed = 'Stauros arrived. Stavros spoke.'
    calls, controls = install(monkeypatch, [[observed]])
    assert ai.translate_segments(source, 'en', 'el') == [{**source[0], 'text': 'Stavros arrived. Stavros spoke.'}]
    assert source == original and len(calls) == 1 and controls


def test_multi_entry_projection_does_not_infer_identity():
    source = segments(['Ο Σταύρος ήρθε. Ο Σταύρος μίλησε.', 'Το όνομα Stauros εμφανίστηκε.'])
    output = segments(['Stauros arrived. Stavros spoke.', 'The name Stauros appeared.'])
    assert ai._translation_result(source, output, 'el', 'en') == output
