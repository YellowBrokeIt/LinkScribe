"""Deterministic controls for the isolated complete-utterance trial."""
from copy import deepcopy
import pytest
import enhancements as e
from probe_complete_utterance_translation import retained_source, utterances, translate_groups


def test_retained_partition_is_lossless_and_does_not_assign_unknown_speakers():
    source = retained_source()
    original = deepcopy(source)
    groups = utterances(source)
    assert [len(g['indices']) for g in groups] == [3, 6, 5, 7]
    assert [i for g in groups for i in g['indices']] == list(range(21))
    for group in groups:
        rows = [source[i] for i in group['indices']]
        assert group['labels'] == [r['speaker'] for r in rows]
        assert group['start'] == rows[0]['start'] and group['end'] == rows[-1]['end']
        assert group['text'] == ' '.join(r['text'] for r in rows)
    assert source == original


def test_known_conflict_and_gap_split_without_inference():
    rows = [{'start': i, 'end': i + 1, 'text': 'word', 'speaker': label}
            for i, label in enumerate(['Speaker 1', 'Unknown speaker', 'Speaker 2', 'Unknown speaker'])]
    rows[-1].update(start=4, end=5)
    assert [g['indices'] for g in utterances(rows)] == [[0, 1], [2], [3]]


@pytest.mark.parametrize('bad', [{'end': float('nan')}, {'start': -1}, {'speaker': ''}, {'text': 'x' * 1001}])
def test_invalid_source_rejected(bad):
    row = {'start': 0, 'end': 1, 'text': 'word', 'speaker': 'Unknown speaker'}
    with pytest.raises(ValueError):
        utterances([{**row, **bad}])


def test_bound_splits_only_at_source_indices():
    rows = [{'start': i, 'end': i + 1, 'text': 'x' * 500, 'speaker': 'Speaker 1'} for i in range(2)]
    assert [g['indices'] for g in utterances(rows)] == [[0], [1]]


@pytest.mark.parametrize('mode', ['success', 'copy', 'length', 'unload'])
def test_bounded_plain_transport_and_provenance(monkeypatch, mode):
    groups = utterances(retained_source())
    original = deepcopy(groups)
    # Constructed controls, not actual model output or semantic evidence.
    replies = iter(['Δεν υπάρχει κίνδυνος οι σύγχρονοι σχολιαστές του Θίμαιου να πέσουν στους παραλογισμούς των Νεοπλατωνικών.',
                    'Ο Τζακ θα γινόταν ο ευτυχισμένος σύζυγος της Εύας και θα παρέμενε ανάμεσα στα βιαστικά καθήκοντα του ανυπόμονου κόσμου.',
                    'Σήμερα γνωρίζουμε καλά ότι ένας αρχαίος φιλόσοφος πρέπει να ερμηνεύεται από τον ίδιο και από...',
                    'Κύριε Νέβερμπεντ, άρχισε ο καπετάνιος, και παρατήρησα ότι μέχρι εκείνη τη στιγμή με είχε γενικά προσφωνήσει ως πρόεδρο.'])
    calls = []
    def transport(path, payload, timeout):
        calls.append(deepcopy(payload))
        if e.is_ollama_control_request(payload):
            return {'done': True, 'done_reason': 'stop' if mode == 'unload' else 'unload'}
        assert path == '/api/chat' and timeout == 240
        assert 'format' not in payload and payload['think'] is False
        text = payload['messages'][-1]['content'] if mode == 'copy' else next(replies)
        return {'done': True, 'done_reason': 'length' if mode == 'length' else 'stop', 'message': {'content': text}}
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    if mode == 'success':
        out = translate_groups(groups)
        assert [{**r, 'text': g['text']} for g, r in zip(groups, out)] == original
    else:
        with pytest.raises((ValueError, e.EnhancementError)):
            translate_groups(groups)
    assert groups == original
    inference = [x for x in calls if not e.is_ollama_control_request(x)]
    assert [x['messages'][-1]['content'] for x in inference] == [g['text'] for g in groups[:len(inference)]]
    assert len(inference) == {'success': 4, 'copy': 4, 'length': 1, 'unload': 2}[mode]
    assert e.is_ollama_control_request(calls[-1])
