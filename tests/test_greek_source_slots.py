"""Development-only source-slot controls, not native inference."""
from copy import deepcopy
import json

import pytest
import enhancements as e
import probe_greek_source_slots as p


ANSWERS = [
    ['Η Χριστίνα οργανώνει το εργαστήριο, ο Πέτρος ελέγχει φρένα και η Ευγενία κρατά κατάλογο· έξι ποδήλατα ελέγχθηκαν, τέσσερα έτοιμα.',
     'Τα δύο χρειάζονται νέα καλώδια· η ομάδα δεν τα χαρακτήρισε ασφαλή. Η Χριστίνα περιμένει προσφορά, δεν στάλθηκε παραγγελία.',
     'Η ανεξόφλητη προσφορά €39.60 αφορά όλα τα καλώδια, όχι κάθε ποδήλατο· χωρίς διαθεσιμότητα αναβάλλεται η παράδοση των δύο.',
     'Η Ευγενία θα ενημερώσει μόνο μετά τον επανέλεγχο του Πέτρου· τέσσερα παραλαμβάνονται, δύο μένουν, δεν αποφασίστηκε ακύρωση δράσης.'],
    ['Η Αμαλία διαβάζει παλιό δείγμα εντολής ακύρωσης για σχολιασμό, όχι πραγματική ανακοίνωση.',
     'Δύο συναντήσεις επιβεβαιώθηκαν, η τρίτη περιμένει τον εισηγητή· η πρώτη γίνεται στην αίθουσα Β αντί της Α στην παλιά διορθωμένη αφίσα.',
     'Ο Θωμάς ρωτά για διαδικτυακή μεταφορά· η Αμαλία λέει ότι δεν αποφασίστηκε, άρα δεν είναι ανακοίνωση.',
     'Δημοσιεύεται μόνο το πρόγραμμα των δύο επιβεβαιωμένων με τη Β· η τρίτη προστίθεται μετά την απάντηση, καμία επιβεβαιωμένη δεν ακυρώθηκε.'],
]


def answer(index):
    return {**{f's{i}': text for i, text in enumerate(ANSWERS[index], 1)}, 'chapter_title': 'Τελικές αποφάσεις'}


@pytest.mark.parametrize('index', [0, 1])
def test_contract_and_transport(monkeypatch, index):
    case = p.cases()[index]
    original = deepcopy(case)
    speech, group, prompt, schema, source, caps = p.request_contract(case)
    assert sum(caps.values()) + 3 <= len(speech) * 3 // 4
    assert source.splitlines() == [f'[s{i}] ' + e._summary_excerpt([part]) for i, part in enumerate(group, 1)]
    calls = []
    def transport(path, request, *, timeout):
        calls.append((path, deepcopy(request), timeout))
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps(answer(index), ensure_ascii=False)}}
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'unit-model')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    result = p.trial(case)
    assert case == original and len(calls) == 2
    path, body, timeout = calls[0]
    assert path == '/api/chat' and timeout == 240
    assert body['messages'] == [{'role': 'system', 'content': prompt}, {'role': 'user', 'content': source}]
    assert body['format'] == schema and body['options'] == {'temperature': 0, 'num_ctx': 8192, 'num_predict': 1024, 'num_thread': 4}
    assert calls[1][2] == 5 and e.is_ollama_control_request(calls[1][1])
    assert result['summary'] == ' '.join(ANSWERS[index])
    assert result['key_points'] == ANSWERS[index]
    assert result['chapters'][0]['start'] == case['segments'][0]['start']


@pytest.mark.parametrize('index', [0, 1])
@pytest.mark.parametrize('mutation', ['missing', 'extra', 'clipped', 'saturated', 'oversized', 'counts', 'newline', 'title'])
def test_reject_invalid_slots(index, mutation):
    case = p.cases()[index]
    fields = answer(index)
    caps = p.request_contract(case)[-1]
    if mutation == 'missing':
        fields.pop('s4')
    elif mutation == 'extra':
        fields['s5'] = 'Επιπλέον.'
    elif mutation == 'clipped':
        fields['s1'] = fields['s1'][:-1]
    elif mutation in ('saturated', 'oversized'):
        fields['s1'] = 'α' * (caps['s1'] - 1 + (mutation == 'oversized')) + '.'
    elif mutation == 'counts':
        fields['s4'] = 'Η τελική απόφαση ανακοινώθηκε.'
    elif mutation == 'newline':
        fields['s1'] = fields['s1'][:2] + '\n' + fields['s1'][2:]
    elif mutation == 'title':
        fields['chapter_title'] = ' '
    with pytest.raises(e.EnhancementError):
        p.validate(case, fields)
