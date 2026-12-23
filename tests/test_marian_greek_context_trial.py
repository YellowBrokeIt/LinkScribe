import pytest
from marian_translation import _greek_context_units, MAX_SOURCE_TOKENS


class Tokenizer:
    def encode(self, text, out_type=str):
        return list(text)


@pytest.mark.parametrize('units,expected', [
    ([(True, 'Η Άννα μίλησε. '), (True, 'Δεν έφυγε.')],
     [(True, 'Η Άννα μίλησε. Δεν έφυγε.')]),
    ([(True, 'Πρώτο. '), (True, 'Δεύτερο. '), (True, 'Τρίτο.')],
     [(True, 'Πρώτο. Δεύτερο. '), (True, 'Τρίτο.')]),
    ([(True, 'Πρώτο. '), (False, '«'), (True, 'Δεύτερο.'), (False, '»')],
     [(True, 'Πρώτο. '), (False, '«'), (True, 'Δεύτερο.'), (False, '»')]),
    ([(True, 'Πρώτο. '), (True, '\n\n'), (True, 'Δεύτερο.')],
     [(True, 'Πρώτο. '), (True, '\n\n'), (True, 'Δεύτερο.')]),
    ([(True, 'Πρώτο.  '), (True, 'Δεύτερο.')],
     [(True, 'Πρώτο.  '), (True, 'Δεύτερο.')]),
    ([(True, 'Πρώτο. '), (True, 'ατελές')],
     [(True, 'Πρώτο. '), (True, 'ατελές')]),
    ([(True, 'Πρώτο. '), (True, 'Δεύτερο.\nΤρίτο.')],
     [(True, 'Πρώτο. '), (True, 'Δεύτερο.\nΤρίτο.')]),
    ([(True, 'α' * MAX_SOURCE_TOKENS + '. '), (True, 'Δεύτερο.')],
     [(True, 'α' * MAX_SOURCE_TOKENS + '. '), (True, 'Δεύτερο.')]),
    ([(True, 'α' * (MAX_SOURCE_TOKENS - 4) + '. '), (True, 'β.')],
     [(True, 'α' * (MAX_SOURCE_TOKENS - 4) + '. β.')]),
    ([(True, 'Πρώτο. '), (True, '   '), (True, 'Δεύτερο.')],
     [(True, 'Πρώτο. '), (True, '   '), (True, 'Δεύτερο.')]),
    ([], []),
])
def test_bounded_pairing_preserves_source(units, expected):
    actual = list(_greek_context_units(iter(units), Tokenizer()))
    assert actual == expected
    assert ''.join(text for _, text in actual) == ''.join(text for _, text in units)
