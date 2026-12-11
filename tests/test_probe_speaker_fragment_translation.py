"""Synthetic transport controls, not evidence of native language quality."""
import json

import pytest
import probe_speaker_fragment_translation as p


RECOVERY = [
    'Υπάρχει', 'δεν υπάρχει κίνδυνος οι σύγχρονοι σχολιαστές του Τιμαίου να πέσουν στις παραδοξότητες',
    'των Νεοπλατωνικών.', 'Ο Τζακ θα γινόταν ο ευτυχισμένος σύζυγος της Εύας',
    'και', 'θα παρέμενε ανάμεσα', 'στα', 'βιαστικά καθήκοντα του', 'ανυπόμονου κόσμου.',
    'Σήμερα,', 'εμείς', 'γνωρίζουμε καλά ότι ένας αρχαίος φιλόσοφος πρέπει να ερμηνεύεται',
    'από τον ίδιο και', 'από...', 'Κύριε Νέβερμπεντ', 'άρχισε',
    'ο καπετάνιος, και παρατήρησα ότι μέχρι εκείνη τη στιγμή', 'αυτός',
    'συνήθως προσφωνούσε', 'εμένα ως', 'πρόεδρο.',
]


@pytest.mark.parametrize('mode', ['retry', 'second-retry', 'first-pass', 'persistent-copy', 'wrong-digest', 'unload-failure'])
def test_probe_report(monkeypatch, tmp_path, mode):
    source = p.retained_source()
    copied = [row['text'] for row in source[:12]]
    replies = iter([RECOVERY[:12], RECOVERY[12:]] if mode == 'first-pass' else
                   [RECOVERY[:12], [row['text'] for row in source[12:]], RECOVERY[12:]] if mode == 'second-retry' else
                   [copied, copied if mode == 'persistent-copy' else RECOVERY[:12], RECOVERY[12:]])
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'qwen3:4b')
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_THREADS', '4')
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_BACKEND', 'ollama')
    monkeypatch.delenv('LINKSCRIBE_TRANSLATION_MODEL', raising=False)
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    def transport(path, payload=None, timeout=1.5):
        if path == '/api/version':
            return {'version': '0.40.12'}
        if path == '/api/tags':
            return {'models': [{'name': 'qwen3:4b', 'digest': 'wrong' if mode == 'wrong-digest' else p.MODEL_DIGEST}]}
        if p.e.is_ollama_control_request(payload):
            return {'done': True, 'done_reason': 'error' if mode == 'unload-failure' else 'unload'}
        return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps({'translations': next(replies)})}}
    monkeypatch.setattr(p.e, 'local_ollama_json', transport)
    output = tmp_path / 'report.json'
    expected = mode in {'retry', 'second-retry', 'first-pass'}
    assert p.run(output) == (0 if expected else 1)
    report = json.loads(output.read_text())
    assert report['complete'] and report['structural_pass'] is expected
    assert report['semantic_quality'] == 'unreviewed' and report['source'] == source
    assert report['raw_retry_exercised'] is (mode in {'retry', 'second-retry', 'persistent-copy', 'unload-failure'})
    if mode == 'second-retry':
        assert report['raw_retry_source_start'] == 12
    if mode == 'persistent-copy':
        assert 'original text unchanged' in report['inference_error']
    if mode == 'wrong-digest':
        assert report['requests'] == []
    else:
        assert report['requests'][-1]['kind'] == 'control'
        assert all(event['raw_evidence_available'] for event in report['requests'])
    if expected:
        assert report['translation'] == [{**row, 'text': text} for row, text in zip(source, RECOVERY)]
