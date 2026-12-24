"""Ordinary typed phrases match transcript whitespace without changing stored text."""
import sqlite3

import pytest

import library


@pytest.mark.parametrize('separator', ['\t', '\r\n', '\u00a0', '\u202f', '  ', '\t \n', '\n'])
@pytest.mark.parametrize('words,query,search_key', [
    (('Pay 50%', 'to Alice.'), '50% to Alice.', library._search_key),
    (('Η Αθήνα', 'σήμερα είναι όμορφη.'), 'ΑΘΗΝΑ ΣΗΜΕΡΑ', library._greek_unaccented_search_key),
    (('Η Αθήνα', 'σήμερα είναι όμορφη.'), 'Αθη\u0301να ση\u0301μερα', library._search_key),
    (('Literal [x]+', 'a.b?'), '[x]+ a.b?', library._search_key),
])
def test_ordinary_phrase_matches_in_sqlite(separator, words, query, search_key):
    body = library._plain([{'text': separator.join(words)}])
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE transcripts (body TEXT)')
        db.execute('INSERT INTO transcripts VALUES (?)', (body,))
        db.create_function('linkscribe_source_matches', 1,
                           lambda value: library._search_text_matches(value, library._search_key(query), search_key),
                           deterministic=True)
        assert db.execute('SELECT body FROM transcripts WHERE linkscribe_source_matches(body) = 1').fetchall() == [(body,)]
        assert db.execute('SELECT body FROM transcripts').fetchone() == (body,)


@pytest.mark.parametrize('body,query,expected', [
    ('alpha\n beta', 'alpha  beta', 1),  # existing explicit-space behavior
    ('alpha\tbeta', 'alpha\tbeta', 1),
    ('alpha beta', 'alpha\tbeta', 0),
    ('alpha\nbeta', 'alpha\nbeta', 1),
    ('alpha beta', 'alpha\nbeta', 0),
    ('alpha beta', 'alpha  beta', 0),
    ('alpha\u00a0beta', 'alphabeta', 0),
    ('alpha beta', 'alpha .eta', 0),
    ('alpha\tbeta', 'alpha [b]eta', 0),
    ('alpha\tbeta', 'alpha betaX', 0),
    ('Αθήνα\tσήμερα', 'Αθηνά σήμερα', 0),
    (None, 'alpha beta', 0),
])
def test_literal_and_negative_search_contract(body, query, expected):
    assert library._search_text_matches(body, library._search_key(query), library._search_key) == expected
