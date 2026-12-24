"""Complete short entries: count-inversion guard before later model batches."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_clipped_satoshi_unit import install, segments, settings


@pytest.mark.parametrize('bad', [True, False])
def test_counted_complete_segment_does_not_spend_later_batch(monkeypatch, bad):
    # Thirteen complete segments require two requests at the ordinary item limit.
    source = segments(['She counted 4 boxes.'] + ['The door is open.'] * 12)
    original = deepcopy(source)
    correct = 'Μέτρησε 4 κουτιά.'
    first = 'Είπε 4 κουτιά.' if bad else correct
    greek = 'Η πόρτα είναι ανοιχτή.'
    calls, controls = install(monkeypatch, [[first] + [greek] * 11, [greek]])
    if bad:
        with pytest.raises(ai.EnhancementError, match='counting objects into a speech act'):
            ai.translate_segments(source, 'el', 'en')
        assert len(calls) == 1
    else:
        assert ai.translate_segments(source, 'el', 'en') == segments([correct] + [greek] * 12)
        assert len(calls) == 2
    assert source == original and controls
    assert calls[0]['format']['properties']['translations']['maxItems'] == 12
