"""Closing decision cues are not limited by topical vocabulary capacity."""
from copy import deepcopy
import math

import pytest
import source_highlights as h


def _term(i):
    return 'topic' + ''.join(chr(97 + i // 26**j % 26) for j in range(4))


def source(language, final=True):
    # Synthetic administrative transcript; the final independent passage has
    # more than 192 distinct topical terms before its closing decision.
    if language == 'en':
        strong = 'the budget correction is not approved unless the committee agrees. '
        closing = 'The final decision was not to publish unless consent is approved.'
        ordinary = 'The provisional decision was not to publish unless consent is approved.'
        repeats = 150
    else:
        strong = 'η διόρθωση δεν εγκρίθηκε εκτός αν συμφωνήσει η επιτροπή. '
        closing = 'Η τελική απόφαση είναι να μην γίνει δημοσίευση εκτός αν δοθεί άδεια.'
        ordinary = 'Η προσωρινή απόφαση είναι να μην γίνει δημοσίευση εκτός αν δοθεί άδεια.'
        repeats = 100
    texts = [f'Item {i}. ' + ' '.join(_term(i * 200 + j) for j in range(180)) + ' ' + strong * repeats
             for i in range(12)]
    texts.append('Routine ' + ' '.join(_term(100000 + i) for i in range(200)) + ' ' +
                 (closing if final else ordinary))
    return [{'start': i * 30, 'end': i * 30 + 29, 'text': text} for i, text in enumerate(texts)]


@pytest.mark.parametrize('language', ['en', 'el'])
@pytest.mark.parametrize('final', [True, False])
def test_closing_decision_after_topic_capacity(language, final):
    segments = source(language, final)
    original = deepcopy(segments)
    first, last = h._passages(segments)[-1]
    assert first == last == 12
    terms, priority = h._features(segments, first, last)
    assert len(terms) == h.MAX_FEATURE_TERMS
    assert not terms.intersection(h._FINAL_CUES) and priority >= 4
    assert bool(set(h._words(segments[-1]['text'])).intersection(h._FINAL_CUES)) is final
    result = h.select_highlights(segments, language)
    h.validate_highlights(result, segments)
    selected = {i for e in result['excerpts'] for i in e['segment_indices']}
    assert (12 in selected) is final
    assert selected - {12}  # retain competing substantive content
    budget = min(h.MAX_EXCERPT_BYTES, max(3000, math.ceil(sum(len(s['text'].encode()) for s in segments) * .4)))
    assert sum(len(e['text'].encode()) for e in result['excerpts']) <= budget
    assert result['warnings'] == [h.NOTICE]
    assert segments == original
    assert result == h.select_highlights(segments, language)


@pytest.mark.parametrize('language', ['en', 'el'])
def test_recovered_closing_decision_survives_backup_restore(tmp_path, monkeypatch, language):
    import library
    import library_backup

    monkeypatch.setattr(library, 'DB_FILE', tmp_path / 'library.sqlite3')
    segments = source(language)
    highlights = h.select_highlights(segments, language)
    assert 12 in {i for e in highlights['excerpts'] for i in e['segment_indices']}
    identifier = 'f' * 32
    library.save(identifier, 'owned-fixture', 'Closing decision', language, 'upload', segments, highlights=highlights)
    original = library.get(identifier)
    assert original['segments'] == segments and original['highlights'] == highlights
    backup, count = library_backup.make_backup()
    assert count == 1 and library.delete(identifier)
    assert library_backup.restore_backup(backup)['imported'] == 1
    assert library.get(identifier) == original
