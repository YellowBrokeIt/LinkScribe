"""Punctuated caption-only cues must not be presented as spoken highlights."""
import copy

import pytest
import source_highlights as h


def source(*texts):
    return [dict(start=i * 10, end=i * 10 + 2, text=text)
            for i, text in enumerate(texts)]


@pytest.mark.parametrize('text', [
    '[Music].', '[noise]... [applause]!', '[Μουσική]· [Σιωπή]·',
    '(Θόρυβος) — [Γέλια]…', '[music], [noise];',
])
def test_punctuated_cues_are_not_speech(text):
    segments = source(text)
    before = copy.deepcopy(segments)
    result = h.select_highlights(segments)
    assert result['excerpts'] == []
    assert result['selected_segment_count'] == 0
    assert h.EMPTY_NOTICE in result['warnings']
    h.validate_highlights(result, segments)
    assert segments == before


@pytest.mark.parametrize('text', [
    '[music]. Do not publish.', '[μουσική]· Η Μαρία είπε όχι.',
    '[music]. [unknown]', '[music] — 42', '[music]. [noise] Real words.',
])
def test_spoken_or_unknown_content_not_discarded(text):
    segments = source(text)
    result = h.select_highlights(segments)
    assert result['excerpts'] == [h._excerpt(segments, 0, 0)]
    h.validate_highlights(result, segments)


@pytest.mark.parametrize('antecedent,bridge,correction', [
    ('The draft price is 900 euros.', '[music]. [applause]!',
     'Correction: only 90 euros was approved, not 900 euros.'),
    ('Η πρόταση έλεγε 900 ευρώ.', '[Μουσική]· [Σιωπή]·',
     'Διόρθωση: εγκρίθηκαν μόνο 90 ευρώ, όχι 900 ευρώ.'),
    ('Three cases passed inspection.', '[music].',
     '[noise]. [applause] — The other two must not be delivered.'),
])
def test_dependency_crosses_punctuated_markers(antecedent, bridge, correction):
    segments = source(antecedent, bridge, correction)
    assert h._passages(segments) == [(0, 2)]
    filler = 'Routine archive report about transport and administration. ' * 30
    long = source(*([filler] * 25 + [antecedent, bridge, correction] + [filler] * 25))
    result = h.select_highlights(long)
    h.validate_highlights(result, long)
    assert any({25, 26, 27}.issubset(e['segment_indices']) for e in result['excerpts'])


def test_previously_saved_punctuated_excerpt_still_valid():
    segments = source('[music]. [noise]!')
    old = dict(kind='source_highlights', version=1,
               method='deterministic_source_selection',
               source_sha256=h._source_details(segments)[0],
               source_segment_count=1, selected_segment_count=1,
               excerpts=[h._excerpt(segments, 0, 0)],
               warnings=[h.NOTICE, h.SHORT_NOTICE])
    h.validate_highlights(old, segments)
    regenerated = h.select_highlights(segments)
    assert regenerated['source_sha256'] == old['source_sha256']
    h.validate_highlights(regenerated, segments)


def test_long_punctuated_marker_sequence_preserves_spoken_tail():
    markers = '[music]. [noise] — ' * 20000
    segments = source(markers)
    assert h.select_highlights(segments)['excerpts'] == []
    assert h._source_details(source(markers + 'Do not publish.'))[2] == [True]
