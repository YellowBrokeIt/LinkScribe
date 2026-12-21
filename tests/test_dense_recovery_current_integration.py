"""Exact-head 5528729 failure paired with prior d399860 native recovery.

Only recorded replies are replayed; this is not fresh native inference or
approval of Greek grammar, meaning or the rest of the archive translation.
"""
from copy import deepcopy
import hashlib
import json
import re

import enhancements as ai
import pytest
from test_translation_surplus_number_recovery import CASE
from test_translation_clipped_satoshi_unit import settings

INITIAL = 'Στην αρχή της συνάντησης του κοινωνικού αρχείου, Μαρία έλεγε 17 ηχογραφήσεις. Μόνο 3 ομιλητές έχαθε συναίνεση για δημόσια διαθέσιμο; τα άλλα καταγραφήματα ήταν ακόμα προσωπικά. Εγράφει τον αριθμό 42 σε ένα κόκκινο ετικέτα για να ταυτοποιηθεί η συστοιχία, όχι για να απαριθμήσει τις ηχογραφήσε: Η ομάδα συμφωνήθηκε ότι η σιωπή ενός άτομου δεν πρέπει να θεωρείται ως άδεια για δημόσια διαθέσιμο.'
RECOVERED = [
    'Στην αρχή της συνεδρίασης του κοινού αρχείου, Μαρία μετρήκε 17 ηχογραφημένες συνεντεύξεις.',
    'Μόνο 3 ομιλητές έχουν συμφωνήσει να δημοσιοποιηθούν; τα άλλα ηχογραφήματα ήταν ακόμα προσωπικά.',
    'Γράφει τον αριθμό 42 σε μια κίτρινη ετικέτα για να αναγνωρίσει το κουτί αποθήκευσης, όχι για να μετρήσει τις συνεντεύξεις.',
    'Ο ομαδικός συμφωνήθηκε ότι η σιωπή ενός άτομου δεν πρέπει να θεωρείται ως άδεια για δημοσίευση.',
]
INITIAL_SHA = '0449cd09957039981230434ccef93b541ba9d08bfc8741f7ca8b9fd67a4d8b6b'
PARENT_SHA = '3a17b6fb28cd6b619bdc948a23715b496b8bc05974d04186ce911802ed8a843e'
RECOVERY_SHA = 'f59a6922e011a70613d180974f0a7fca47310ce4da3252fe0e3696e0105f3460'


def digest(payload):
    return hashlib.sha256(json.dumps(payload, ensure_ascii=True, sort_keys=True,
                                     separators=(',', ':')).encode()).hexdigest()


class NextParagraph(Exception):
    pass


@pytest.mark.parametrize('bad', [None, 'count', 'box', 'length'])
def test_exact_failure_reaches_validated_recovery(monkeypatch, bad):
    source = deepcopy(CASE['segments'])
    snapshot = deepcopy(source)
    calls, controls = [], []

    def reply(path, payload, timeout):
        assert path == '/api/chat'
        if ai.is_ollama_control_request(payload):
            assert timeout == 5
            controls.append(payload)
            return {'done': True, 'done_reason': 'unload'}
        assert timeout == 240
        calls.append(deepcopy(payload))
        if len(calls) == 1:
            # The first request now adds one positive counting hint. Preserve
            # the recorded fingerprint of all other request fields.
            prior = deepcopy(payload)
            hint = ai._INITIAL_COUNTED_OBJECT_GUIDANCE
            assert prior['messages'][0]['content'].count(hint) == 1
            prior['messages'][0]['content'] = prior['messages'][0]['content'].replace(hint, '')
            assert digest(prior) == INITIAL_SHA
            translations = [INITIAL]
        elif len(calls) == 2:
            assert digest(payload) == RECOVERY_SHA
            assert payload['options']['num_predict'] == 848
            pattern = payload['format']['properties']['translations']['items']['pattern']
            assert not re.fullmatch(pattern, 'English text.", // commentary Ελληνικά.')
            translations = RECOVERED.copy()
            if bad == 'count':
                translations[0] = translations[0].replace('μετρήκε', 'έλεγε')
            elif bad == 'box':
                translations[2] = translations[2].replace('κουτί αποθήκευσης', 'συστοιχία')
            elif bad == 'length':
                return {'done': True, 'done_reason': 'length', 'message': {'content': '{}'}}
        else:
            raise NextParagraph()
        return {'done': True, 'done_reason': 'stop', 'message': {
            'role': 'assistant', 'content': json.dumps({'translations': translations})}}

    monkeypatch.setattr(ai, 'local_ollama_json', reply)
    error = {'count': 'counting objects into a speech act', 'box': 'storage box into an array',
             'length': 'response limit'}
    if bad:
        with pytest.raises(ai.EnhancementError, match=error[bad]):
            ai.translate_segments(source, 'el', 'en')
    else:
        with pytest.raises(NextParagraph):
            ai.translate_segments(source, 'el', 'en')
    assert source == snapshot and controls and len(calls) == (2 if bad else 3)
