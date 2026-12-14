"""Optimized folding must preserve the previous search's exact Unicode semantics."""
import random
import unicodedata

import pytest
import library


REFERENCE = str.maketrans('άέήίόύώΐΰ', 'αεηιουωϊϋ')


def reference(value):
    if value is None:
        return None
    return library._search_key(value).translate(REFERENCE)


@pytest.mark.parametrize('text', [None, '', 'ASCII only 50% _', 'ΆΈΉΊΌΎΏΐΰ',
    'Μαΐου Μαϊου Μαιου', 'πότε ποτέ ΠΟΤΕ', 'café Straße İ ﬃ',
    'ᾄ ἄ ά α\u0301 ι\u0308\u0301', 'Aθήνα café Ελληνικά 🎙️',
    '\x00\U0010ffff\u0301'])
def test_optimized_fold_preserves_previous_result(text):
    assert library._greek_unaccented_search_key(text) == reference(text)


def test_every_unicode_scalar_and_deterministic_mixed_sequences():
    # Separating scalar values prevents adjacent combining marks from
    # changing the individual cases through canonical composition.
    for start in range(0, 0x110000, 4096):
        block = ' '.join(chr(i) for i in range(start, min(start + 4096, 0x110000))
                         if not 0xD800 <= i <= 0xDFFF)
        assert library._greek_unaccented_search_key(block) == reference(block)
    rng = random.Random(20261214)
    alphabet = 'άέήίόύώΐΰΆΈΉΊΌΎΏαβγΣςσΑÉéİßﬃ🎙\u0301\u0308\u0345\u0313\u0342 '
    for _ in range(500):
        mixed = ''.join(rng.choices(alphabet, k=rng.randrange(0, 256)))
        for form in ('NFC', 'NFD', 'NFKC', 'NFKD'):
            text = unicodedata.normalize(form, mixed)
            assert library._greek_unaccented_search_key(text) == reference(text)
