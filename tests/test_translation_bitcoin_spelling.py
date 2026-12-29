"""Source-bound spelling, including the actual December 24 native output."""
from copy import deepcopy

import enhancements as ai
import pytest


@pytest.mark.parametrize('before,after,expected', [
    ('The article discusses Bitcoin.', 'Το άρθρο εξετάζει το Βιτκοιν.', 'Το άρθρο εξετάζει το Bitcoin.'),
    ('Bitcoin was discussed.', 'Το Βιτκόιν συζητήθηκε.', 'Το Bitcoin συζητήθηκε.'),
    ('The archive mentions Bitcoin. It is not a euro.', 'Το αρχείο αναφέρει Βιτκοΐν. Δεν είναι ευρώ.', 'Το αρχείο αναφέρει Bitcoin. Δεν είναι ευρώ.'),
    ('The article discusses Bitcoin.', 'Το άρθρο εξετάζει το Μπίτκοϊν.', None),
    ('The article discusses Bitcoin.', 'Το άρθρο εξετάζει το Bitcoin.', None),
    ('The article discusses Bitcoin.', 'Το άρθρο εξετάζει το BTC.', None),
    ('The article discusses BTC.', 'Το άρθρο εξετάζει το Βιτκοιν.', None),
    ('The article discusses Bitcoin Cash.', 'Το άρθρο εξετάζει το Βιτκοιν Cash.', None),
    ('The article discusses Bitcoin and BTC.', 'Το άρθρο εξετάζει το Βιτκοιν.', None),
    ('The article discusses Bitcoin twice: Bitcoin.', 'Το άρθρο εξετάζει το Βιτκοιν.', None),
    ('The article discusses Bitcoin.', 'Το άρθρο εξετάζει το Βιτκοιν και το Μπίτκοϊν.', None),
    ('The article discusses Bitcoin.', 'Το άρθρο εξετάζει το Βιτκοιν και το Bitcoin.', None),
    ('The article discusses Bitcoin.', 'Το άρθρο εξετάζει το Βιτκοιν και το BTC.', None),
    ('The article says "Bitcoin".', 'Το άρθρο λέει «Βιτκοιν».', None),
    ('The article says Bitcoin.', 'Το άρθρο λέει «Βιτκοιν».', None),
    ('See Bitcoin.org.', 'Δείτε Βιτκοιν.org.', None),
    ('The label is #Bitcoin.', 'Η ετικέτα είναι #Βιτκοιν.', None),
    ('The label is Bitcoin-test.', 'Η ετικέτα είναι Βιτκοιν-test.', None),
    ('The article discusses Bitcoin. It was published.', 'Το άρθρο δημοσιεύθηκε. Αναφέρει Βιτκοιν.', None),
    ('The article discusses Bitcoin. It was published.', 'Το άρθρο αναφέρει Βιτκοιν και δημοσιεύθηκε.', None),
    ('The article discusses Bitcoin.\nIt was published.', 'Το άρθρο αναφέρει Βιτκοιν.\nΔημοσιεύθηκε.', None),
    ('The article discusses Bitcoin.', 'Το άρθρο εξετάζει το Βιτκοιν-test.', None),
    ('The article discusses Bitcoin.', 'Το άρθρο εξετάζει το Βιτκοιν και το Μπίτκοϊν.', None),
    ('The label is `Bitcoin`.', 'Η ετικέτα είναι Βιτκοιν.', None),
])
def test_spelling_projection(before, after, expected):
    assert ai._restore_bitcoin_spelling(before, after) == (after if expected is None else expected)


def test_retained_native_result_keeps_amounts_and_segment_metadata():
    # Actual final native output from development case dev-en-el-bitcoin-amounts,
    # artifact 17729128077 (24 December 2026), before the spelling projection.
    source = [
        {'start': 1.0, 'end': 7.0, 'text': 'The receipt shows €12.50 for 2 items. The separate transfer is 5,000 sats, not 500 sats.', 'speaker': 'Speaker 1'},
        {'start': 7.0, 'end': 12.0, 'text': 'The note mentions Bitcoin. It does not say that euros and sats are the same unit.', 'speaker': 'Speaker 1'},
    ]
    native = [
        {**source[0], 'text': 'Η απόδειξη δείχνει €12,50 για 2 προϊόντα. Η απομονωμένη μεταφορά είναι 5000 sats, όχι 500 sats.'},
        {**source[1], 'text': 'Η σημείωση αναφέρει Βιτκοιν. Δεν λέει ότι οι ευρώ και οι sats είναι ίδια μονάδα.'},
    ]
    before = deepcopy((source, native))
    result = ai._translation_result(source, native, 'en', 'el')
    assert result == [native[0], {**native[1], 'text': native[1]['text'].replace('Βιτκοιν', 'Bitcoin')}]
    assert (source, native) == before
