"""Captured 4292107 native JSON escape failure; no fresh inference is implied."""
from copy import deepcopy
import re

import enhancements as ai
import pytest
from test_translation_surplus_number_recovery import CASE, split_reference

# Actual first response from artifact 17336168845 (case long-en-el-community-archive).
ACTUAL = 'Στην αρχή της συνάντησης του κοινωνικού αρχείου, Μαρία έλεγε 17 ηχογραφήσεις. Μόνο 3 ομιλητές έχαθε συναίνεση για δημόσια διαθέσιμο; τα άλλα καταγραφήματα ήταν ακόμα προσωπικά. Εγράφει τον αριθμό 42 σε ένα κόκκινο ετικέτα για να ταυτοποιηθεί η συστοιχία, όχι για να απαριθμήσει τις ηχογραφήσε: Η ομάδα συμφωνήθηκε ότι η σιωπή ενός άτομου δεν πρέπει να θεωρείται ως άδεια για δημόσια διαθέσιμο.'
# Exact initial portion of the length-exhausted second response, after the opening quote.
RAW_PREFIX = 'At the start of the community archive meeting, Maria counted 1:17 recorded interviews.",  // This is a translation of the first sentence, but the original says "17", not "1:17".'


def test_native_frame_cannot_absorb_raw_json_delimiters(monkeypatch):
    source = deepcopy(CASE['segments'])
    snapshot = deepcopy(source)
    calls = []
    monkeypatch.setattr(ai, 'translation_backend', lambda: 'ollama')
    monkeypatch.setattr(ai, 'translation_profile', lambda: 'json')

    def reply(payload):
        calls.append(deepcopy(payload))
        if len(calls) == 1:
            return {'translations': [ACTUAL]}
        raise ai._OllamaResponseLimit('captured native response limit')

    monkeypatch.setattr(ai, '_ollama', reply)
    with pytest.raises(ai._OllamaResponseLimit):
        ai.translate_segments(source, 'el', 'en')
    assert source == snapshot and len(calls) == 2
    spec = calls[1]['response_schema']['properties']['translations']
    assert spec['minItems'] == spec['maxItems'] == 4
    pattern = spec['items']['pattern']
    # Appending a Greek ending is a synthetic reachability witness, not a model reply.
    raw_witness = RAW_PREFIX + ' Ελληνικά.'
    assert not re.fullmatch(pattern, raw_witness)
    assert not re.fullmatch(pattern, 'Maria \\ είπε 17.')
    for sentence in split_reference(CASE['reference_translations'][0].split('\n\n')[0]):
        assert re.fullmatch(pattern, sentence)
    for sentence in ('Dr. Μαρία μίλησε.', '42.5 ευρώ.', 'Η τιμή είναι 42.5.', 'Maria είπε 17.'):
        assert re.fullmatch(pattern, sentence)
    assert not re.fullmatch(pattern, 'Maria said 17.')
    assert not re.fullmatch(pattern, 'Μαρία...')
