"""Combined review branches: recovery and final name projection coexist."""
from copy import deepcopy

import enhancements as ai
import pytest
from test_translation_clipped_satoshi_unit import install, segments
from test_translation_financial_charge import ACTUAL, CORRECTED, SOURCE


@pytest.mark.parametrize("valid", [True, False])
def test_charge_retry_and_repeated_name_projection(monkeypatch, valid):
    source = segments([SOURCE + " Eleni reviewed the receipt."])
    observed = ACTUAL + " Ηλένη εξέτασε την απόδειξη."
    repaired = CORRECTED + " Ηλένη εξέτασε την απόδειξη."
    before = deepcopy(source)
    calls, controls = install(monkeypatch, [[observed], [repaired if valid else observed]])
    if valid:
        expected = repaired.replace("Ελένι", "Ελένη").replace("Ηλένη", "Ελένη")
        assert ai.translate_segments(source, "el", "en") == [{**source[0], "text": expected}]
    else:
        with pytest.raises(ai.EnhancementError, match="financial charge into a portfolio"):
            ai.translate_segments(source, "el", "en")
    assert source == before and len(calls) == 2 and controls


def test_name_repair_does_not_mutate_failed_final_result():
    source = segments([SOURCE + " Eleni reviewed the receipt."])
    result = segments([ACTUAL + " Ηλένη εξέτασε την απόδειξη."])
    snapshot = deepcopy((source, result))
    with pytest.raises(ai.EnhancementError, match="financial charge into a portfolio"):
        ai._translation_result(source, result, "en", "el")
    assert (source, result) == snapshot
