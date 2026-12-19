"""Request-only anchors for explicit differently colored objects.

Retained model errors from exact-head artifact 17084303293; successful
alternatives are synthetic and do not certify semantic quality.
"""
from copy import deepcopy

import pytest
import enhancements as ai
from test_translation_reference_recovery import install, segments
from test_translation_color_objects import SOURCE, GOOD


@pytest.fixture(autouse=True)
def clean_settings(monkeypatch):
    for key in ('LINKSCRIBE_TRANSLATION_MODEL', 'LINKSCRIBE_TRANSLATION_BACKEND',
                'LINKSCRIBE_OLLAMA_MODEL', 'LINKSCRIBE_OLLAMA_RETAIN_MODELS'):
        monkeypatch.delenv(key, raising=False)


def test_first_request_anchors_without_extra_inference(monkeypatch):
    source = segments(SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, [GOOD])
    assert ai.translate_segments(source, 'el', 'en') == segments(GOOD)
    assert source == original and len(calls) == 1
    message = calls[0]['messages'][0]['content']
    assert 'blue cable = μπλε καλώδιο' in message
    assert 'red folder = κόκκινος φάκελος' in message
    assert calls[0]['response_schema']['properties']['translations']['maxItems'] == 3
    assert calls[0]['messages'][1]['content'].endswith(ai._translation_json(SOURCE))


@pytest.mark.parametrize('cores,source,target', [
    (['A red folder.'], 'en', 'el'),
    (['A red folder.', 'A blue cable.'], 'en', 'el'),
    (['A red folder and a red cable.'], 'en', 'el'),
    (['A red and blue cable and a green folder.'], 'en', 'el'),
    (['A red cable or blue cable and a yellow folder.'], 'en', 'el'),
    (['Ένας κόκκινος φάκελος και ένα μπλε καλώδιο.'], 'el', 'en'),
])
def test_initial_hint_is_narrow(cores, source, target):
    assert ai._initial_color_lexicon(cores, source, target) == ''


def test_actual_failed_outputs_still_rejected(monkeypatch):
    # The 050bae7 artifact returned the source English prose on the retry.
    bad = [
        'Elena βρήκε ένα κόκκινο φάκος, ένα πράσινο καλώδιο και ένα μικρό μικρόφωνο.',
        'Επέστρεψε μόνο το φάκος στο Κώστα; διατήρησε το καλώδιο και το μικρόφωνο για την ηχογραφήση.',
        'Η ηχογραφήση ξεκινά στις 18:30, όχι στις  18:03.',
    ]
    retry = [
        'Elena found a red folder, a blue cable, and a small microphone.',
        'She returned only the folder to Kost: she kept the cable and microphone for the recording.',
    ]
    source = segments(SOURCE)
    original = deepcopy(source)
    calls = install(monkeypatch, [bad, retry])
    with pytest.raises(ai.EnhancementError):
        ai.translate_segments(source, 'el', 'en')
    assert source == original and len(calls) == 2
