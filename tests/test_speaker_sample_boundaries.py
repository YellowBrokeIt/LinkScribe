"""Preserve real sample geometry at the acoustic-to-text boundary."""
import pytest
import diarization as speaker


def decisions(windows):
    return [dict(speaker='Speaker 1', similarity=.8, margin=.2, reason=None) for _ in windows]


@pytest.mark.parametrize('boundary', [8002, 8003, 8006, 8007])
def test_adjacent_short_and_labeled_regions_have_exact_shared_boundary(boundary):
    regions = [dict(start=0, end=boundary), dict(start=boundary, end=boundary+40000)]
    windows, _ = speaker.make_windows(regions, speaker.DiarizationConfig())
    turns = speaker.make_turns(regions, windows, decisions(windows))
    assert len(turns) == 2
    assert turns[0]['speaker'] is None
    assert turns[0]['end'] == turns[1]['start'] == boundary / speaker.SAMPLE_RATE
    assert turns[1]['end'] == (boundary+40000) / speaker.SAMPLE_RATE


@pytest.mark.parametrize('end', [40001, 40002, 40003, 40007])
def test_unobserved_tail_retains_exact_extent(end):
    regions = [dict(start=0, end=end)]
    windows, _ = speaker.make_windows(regions, speaker.DiarizationConfig())
    turns = speaker.make_turns(regions, windows, decisions(windows))
    assert len(turns) == 2
    assert turns[0]['end'] == turns[1]['start'] == 2.5
    assert turns[1]['speaker'] is None
    assert turns[1]['end'] == end / speaker.SAMPLE_RATE
    assert turns[1]['start'] < turns[1]['end']


def test_distinct_regions_do_not_merge_over_one_sample_gap():
    regions = [dict(start=1, end=40001), dict(start=40002, end=80002)]
    windows, _ = speaker.make_windows(regions, speaker.DiarizationConfig())
    turns = speaker.make_turns(regions, windows, decisions(windows))
    assert len(turns) == 2
    assert turns[0]['end'] == 40001 / speaker.SAMPLE_RATE
    assert turns[1]['start'] == 40002 / speaker.SAMPLE_RATE
