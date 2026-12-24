"""Bounded phrase search retains Unicode, literal and window-boundary semantics."""
import random
import re
import sqlite3

import pytest

import library


@pytest.mark.parametrize('separator', ['\t', '\r\n', '\u00a0', '\u202f', '  ', '\t \n', '\n'])
@pytest.mark.parametrize('offset', [65530, 65534, 65535, 65536, 65537])
def test_match_across_window(offset, separator):
    body = 'x' * offset + 'Αθήνα' + separator + 'σήμερα!'
    term = library._search_key('ΑΘΗΝΑ ΣΗΜΕΡΑ!')
    with sqlite3.connect(':memory:') as db:
        db.execute('CREATE TABLE transcripts (body TEXT)')
        db.execute('INSERT INTO transcripts VALUES (?)', (body,))
        db.create_function('match_phrase', 1, lambda value: library._search_text_matches(
            value, term, library._greek_unaccented_search_key), deterministic=True)
        assert db.execute('SELECT body FROM transcripts WHERE match_phrase(body)').fetchall() == [(body,)]
        assert db.execute('SELECT body FROM transcripts').fetchone() == (body,)


@pytest.mark.parametrize('body,term,expected', [
    ('x' * 65533 + 'a\t' + '\u00a0' * 140000 + 'b', 'a b', 1),
    ('x' * 65533 + 'a\t' + '\u00a0' * 140000 + 'c', 'a b', 0),
    ('x' * 65535 + '[a]\t' + 'b.c?', '[a] b.c?', 1),
    ('x' * 65535 + '[a]\t' + 'bxc?', '[a] b.c?', 0),
    ('a\t' * 100000 + 'b', 'a ' * 95 + 'b', 1),
    ('a\t' * 100000 + 'c', 'a ' * 95 + 'b', 0),
    ('a\n b', 'a  b', 1),
    ('a\tb', 'a  b', 0),
    ('a b', 'a\tb', 0),
])
def test_literal_and_multichunk_cases(body, term, expected):
    assert library._search_text_matches(body, term, library._search_key) == expected


def test_matches_reference_regex_for_seeded_inputs():
    rng = random.Random(574)
    alphabet = 'ab.[]αβ \t\r\n\u00a0\u202f\x1c\x85'
    for _ in range(150):
        body = ''.join(rng.choices(alphabet, k=120))
        term = ' '.join(''.join(rng.choices('ab.[]αβ', k=rng.randrange(1, 4)))
                        for _ in range(rng.randrange(2, 5)))
        key = library._search_key(body)
        term = library._search_key(term)
        expected = bool(re.search(r'\s+'.join(re.escape(word) for word in term.split(' ')), key))
        assert library._search_text_matches(body, term, library._search_key) == expected
