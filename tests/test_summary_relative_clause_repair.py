"""A captured split list entry and exact-attestation controls; not model QA."""
import pytest
import enhancements as e

# Actual a1d407f summary evaluation, artifact 16037253891, workshop counts.
HEAD = 'Μέχρι το τέλος δοκιμής ελεγχθήκαν έξι ποδήλατα'
TAIL = 'Από τα οποία τέσσερα ήταν έτοιμα για χρήση'
SENTENCE = HEAD + ', ' + TAIL[0].lower() + TAIL[1:]


def test_captured_greek_relative_clause_is_joined_without_losing_words():
    summary = 'Η Ευγενία κρατά κατάλογο συμμετεχόντων. ' + SENTENCE + '. Τα δύο άλλα χρειάζονται νέα καλώδια.'
    points = ['Η Ευγενία κρατά κατάλογο συμμετεχόντων', HEAD, TAIL, 'Τα δύο άλλα χρειάζονται νέα καλώδια']
    result = e._summary_result({'summary': summary, 'key_points': points}, [])
    assert result == {'summary': summary, 'key_points': [points[0], SENTENCE, points[-1]], 'chapters': []}
    assert len(points) == 4


@pytest.mark.parametrize('summary,points', [
    (SENTENCE.replace('τέσσερα', 'τρία') + '.', [HEAD, TAIL]),
    ('Προηγουμένως ' + SENTENCE + '.', [HEAD, TAIL]),
    (SENTENCE + ' υπό όρους.', [HEAD, TAIL]),
    (SENTENCE + '.', [HEAD + '.', TAIL]),
    (SENTENCE + '.', [TAIL, HEAD]),
    (SENTENCE + '.', [HEAD, 'Άλλο σημείο', TAIL]),
    (SENTENCE + '.', [HEAD, TAIL.replace('Από τα οποία', 'Από αύριο')]),
    (SENTENCE + '.', [HEAD, TAIL + '.']),
    ('Α' * 150 + ', από τα οποία δύο είναι έτοιμα.', ['Α' * 150, 'Από τα οποία δύο είναι έτοιμα']),
])
def test_unattested_or_overlong_merge_is_not_guessed(summary, points):
    # A trailing period on the fragment is attested by the full sentence.
    if points == [HEAD, TAIL + '.']:
        assert e._join_attested_summary_points(summary, points) == [SENTENCE + '.']
    else:
        assert e._join_attested_summary_points(summary, points) == points


def test_english_attested_relative_clause():
    assert e._join_attested_summary_points('Six bikes were checked, of which four are ready.',
        ['Six bikes were checked', 'Of which four are ready']) == ['Six bikes were checked, of which four are ready']


def test_repair_does_not_hide_duplicates():
    with pytest.raises(e.EnhancementError, match='duplicate key points'):
        e._summary_result({'summary': SENTENCE + '.', 'key_points': [HEAD, TAIL, SENTENCE]}, [])
