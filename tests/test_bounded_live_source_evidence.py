"""Independent controls for physical-bound live-source evidence."""
import pytest
from smoke_real_links import expected_saved_segments


def cue(start, end, text='speech'):
    return dict(start=start, end=end, text=text)


def test_observed_dailymotion_tail_clamp():
    assert expected_saved_segments([cue(733.98, 735.98, ' You')], 734.1453125) == [
        cue(733.98, 734.145, 'You')]


def test_rounding_keeps_physical_bound_and_order():
    assert expected_saved_segments([cue(1.0006, 2), cue(1.0007, 1.0008)], 1.9996) == [
        cue(1.0006, 1.9996), cue(1.0007, 1.0008)]
    assert expected_saved_segments([cue(0, 3), cue(0, 1), cue(1, 2, ' ')], 2.1237) == [
        cue(0, 2.1237), cue(0, 1)]


@pytest.mark.parametrize('raw', [[cue(-1, 2)], [cue(3, 4)], [cue(1, 1)],
                                 [cue(0, float('inf'))], [cue(True, 2)],
                                 [cue(1, 2), cue(0, 2)], [cue(1, 2, ' ')]])
def test_invalid_or_empty_projection_is_rejected(raw):
    with pytest.raises(AssertionError):
        expected_saved_segments(raw, 3)
