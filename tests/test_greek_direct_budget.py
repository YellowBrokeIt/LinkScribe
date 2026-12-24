"""Development trial controls; no native inference or semantic approval."""
from copy import deepcopy
import json

import pytest
import enhancements as e
import probe_greek_direct_budget as p


ANSWERS = [
    ['Ελέγχθηκαν έξι ποδήλατα: τέσσερα έτοιμα, δύο χρειάζονται καλώδια.',
     'Η Χριστίνα περιμένει την τελική προσφορά πριν στείλει την παραγγελία.',
     'Η ανεξόφλητη προσφορά είναι €39.60 συνολικά· χωρίς διαθεσιμότητα αναβάλλεται η παράδοση των δύο.',
     'Η Ευγενία θα ενημερώσει τους ιδιοκτήτες μόνο μετά τον νέο έλεγχο του Πέτρου.',
     'Τα τέσσερα μπορούν να παραληφθούν, τα δύο μένουν στο εργαστήριο· δεν αποφασίστηκε ακύρωση.'],
    ['Η Αμαλία παρουσιάζει εντολή γενικής ακύρωσης ως παλιό δείγμα για σχολιασμό, όχι πραγματική ανακοίνωση.',
     'Δύο συναντήσεις επιβεβαιώθηκαν, η τρίτη εκκρεμεί ώσπου να απαντήσει ο εισηγητής.',
     'Η πρώτη γίνεται στην αίθουσα Β· η παλιά αφίσα με την Α διορθώθηκε.',
     'Η ερώτηση του Θωμά για διαδικτυακή συνάντηση δεν ήταν απόφαση, διευκρίνισε η Αμαλία.',
     'Θα δημοσιευτεί μόνο το επιβεβαιωμένο πρόγραμμα με τη Β· καμία επιβεβαιωμένη δεν ακυρώθηκε.'],
]


def answer(index):
    return {'sentences': ANSWERS[index].copy(), 'key_points': [5, 1], 'chapter_title': 'Τελικές αποφάσεις'}


@pytest.mark.parametrize('length', [600, 859, 872, 1000, 1800, 3200])
def test_every_grammar_branch_bounds_the_join(length):
    schema = p.budget_schema(length)
    branches = schema['properties']['sentences']['anyOf']
    assert len(branches) == e._greek_direct_sentence_limit(length) - 2
    for branch in branches:
        count = branch['minItems']
        cap = branch['items']['maxLength']
        assert branch['maxItems'] == count and 2 <= cap < 240
        assert len(' '.join(['α' * cap] * count)) <= length * 3 // 4
        assert cap == min(239, (length * 3 // 4 - count + 1) // count)


@pytest.mark.parametrize('index', [0, 1])
def test_trial_retains_exact_input_and_bounded_transport(monkeypatch, index):
    case = p.cases()[index]
    before = deepcopy(case)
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
    speech, group, prompt, schema = p.request_contract(case)
    assert case == before and len(calls) == 2
    path, body, timeout = calls[0]
    assert path == '/api/chat' and timeout == 240
    assert body['messages'][1]['content'] == e._summary_excerpt(group)
    assert body['format'] == schema and body['options'] == {'temperature': 0, 'num_ctx': 8192, 'num_predict': 1024, 'num_thread': 4}
    assert len(prompt.encode()) <= 1800 and f'{len(speech.split()) * 3 // 5} λέξεις συνολικά' in prompt
    assert calls[1][2] == 5 and e.is_ollama_control_request(calls[1][1])
    assert result['summary'] == ' '.join(ANSWERS[index])
    assert result['key_points'] == [ANSWERS[index][4], ANSWERS[index][0]]
    assert result['chapters'][0]['start'] == case['segments'][0]['start']


@pytest.mark.parametrize('index', [0, 1])
@pytest.mark.parametrize('mutation', ['saturated', 'oversized', 'few', 'count', 'missing_title', 'invalid_ref', 'fragment'])
def test_reject_ignored_schema_and_changed_facts(index, mutation):
    case = p.cases()[index]
    fields = answer(index)
    if mutation in ('saturated', 'oversized'):
        speech, *_ = p.request_contract(case)
        cap = p.bounds(len(speech))[len(fields['sentences'])]
        fields['sentences'][1] = 'α' * (cap - 1 + (mutation == 'oversized')) + '.'
    elif mutation == 'few':
        fields['sentences'] = fields['sentences'][:2]
        fields['key_points'] = [1]
    elif mutation == 'count':
        fields['sentences'][0 if index == 0 else 1] = 'Τρεις συναντήσεις επιβεβαιώθηκαν.'
    elif mutation == 'missing_title':
        fields.pop('chapter_title')
    elif mutation == 'invalid_ref':
        fields['key_points'] = [6]
    elif mutation == 'fragment':
        fields['sentences'][1] = 'Ατελής φράση'
    with pytest.raises(e.EnhancementError):
        p.validate(case, fields)
