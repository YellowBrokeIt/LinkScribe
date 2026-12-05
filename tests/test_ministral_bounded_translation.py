"""Isolated alternate-model workload test; reference replies are not inference."""
from copy import deepcopy
import json
from pathlib import Path

import enhancements as e
import pytest


def archive_case():
    corpus = json.loads((Path(__file__).parent / 'fixtures' / 'translation_quality_cases.json').read_text(encoding='utf-8'))
    return next(case for case in corpus['cases'] if case['id'] == 'long-en-el-community-archive')


def test_ministral_archive_requests_one_complete_paragraph_at_a_time(monkeypatch):
    case = archive_case()
    segments = deepcopy(case['segments'])
    paragraphs = segments[0]['text'].split('\n\n')
    reference = case['reference_translations'][0].split('\n\n')
    assert len(paragraphs) == len(reference) == 8
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'ministral-3:3b')
    monkeypatch.delenv('LINKSCRIBE_TRANSLATION_MODEL', raising=False)
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_BACKEND', 'ollama')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    requests = []
    controls = []

    def transport(path, request, *, timeout):
        if e.is_ollama_control_request(request):
            controls.append(len(requests))
            return {'done': True, 'done_reason': 'unload'}
        index = len(requests)
        assert path == '/api/chat' and timeout == 240
        assert request['options']['num_predict'] == 1024
        encoded = request['messages'][1]['content'].split('JSON input: ', 1)[1]
        assert len(encoded.encode('utf-8')) <= 500
        assert json.loads(encoded) == [{'id': 0, 'text': paragraphs[index]}]
        assert request['format']['properties']['translations']['maxItems'] == 1
        requests.append(deepcopy(request))
        return {'done': True, 'done_reason': 'stop', 'message': {'content': json.dumps({'translations': [reference[index]]}, ensure_ascii=False)}}

    monkeypatch.setattr(e, 'local_ollama_json', transport)
    translated = e.translate_segments(segments, 'el', 'en')
    assert translated == [{**segments[0], 'text': case['reference_translations'][0]}]
    assert segments == case['segments'] and len(requests) == 8
    assert controls == [2, 4, 6, 8]


@pytest.mark.parametrize('model,source,target', [('qwen3:4b','en','el'), ('ministral-3:3b','el','en'), ('ministral-3:3b-other','en','el')])
def test_other_model_or_direction_keeps_regular_budget(monkeypatch, model, source, target):
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', model)
    monkeypatch.delenv('LINKSCRIBE_TRANSLATION_MODEL', raising=False)
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_BACKEND', 'ollama')
    captured = []
    text = 'a' * 750
    def transport(path, request, *, timeout):
        if e.is_ollama_control_request(request):
            return {'done': True, 'done_reason': 'unload'}
        captured.append(request)
        return {'done': True, 'done_reason': 'length', 'message': {'content': ''}}
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError, match='response limit'):
        e.translate_segments([{'start': 0, 'end': 1, 'text': text}], target, source)
    assert len(captured) == 1
    assert captured[0]['options']['num_predict'] == 2048
    assert json.loads(captured[0]['messages'][1]['content'].split('JSON input: ',1)[1]) == [{'id':0,'text':text}]


def test_ministral_rejects_capped_response_without_returning_partial_translation(monkeypatch):
    monkeypatch.setenv('LINKSCRIBE_OLLAMA_MODEL', 'ministral-3:3b')
    monkeypatch.delenv('LINKSCRIBE_TRANSLATION_MODEL', raising=False)
    monkeypatch.setenv('LINKSCRIBE_TRANSLATION_BACKEND', 'ollama')
    monkeypatch.delenv('LINKSCRIBE_OLLAMA_RETAIN_MODELS', raising=False)
    case = archive_case()
    source = deepcopy(case['segments'])
    calls = []
    def transport(path, request, *, timeout):
        if e.is_ollama_control_request(request):
            calls.append('unload')
            return {'done': True, 'done_reason': 'unload'}
        assert request['options']['num_predict'] == 1024 and timeout == 240
        calls.append('inference')
        return {'done': True, 'done_reason': 'length', 'message': {'content': '{"translations":["Ατελές'}}
    monkeypatch.setattr(e, 'local_ollama_json', transport)
    with pytest.raises(e.EnhancementError, match='response limit'):
        e.translate_segments(source, 'el', 'en')
    assert calls == ['inference','unload'] and source == case['segments']
