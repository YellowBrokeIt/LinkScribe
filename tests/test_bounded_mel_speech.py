import copy
import wave

import numpy as np
import pytest
from qa_bounded_mel_speech import BLOCK_FRAMES, RATE, compare, digest, prepare


def test_prepare_retained_actual_bilingual_audio(tmp_path):
    a = prepare(tmp_path / 'a')
    b = prepare(tmp_path / 'b')
    assert a == b
    for lang, count in [('en', 6), ('el', 10)]:
        spec = a[lang]
        assert len(spec['clips']) == count and spec['samples'] > BLOCK_FRAMES * 160
        with wave.open(str(tmp_path / 'a' / (lang + '.wav')), 'rb') as source:
            assert (source.getframerate(), source.getnchannels(), source.getsampwidth()) == (RATE, 1, 2)
            pcm = np.frombuffer(source.readframes(source.getnframes()), dtype='<i2')
        assert digest(pcm.astype(np.float32) / 32768) == spec['decoded_sha256']
        for clip in spec['clips']:
            assert digest(pcm[clip['start_sample']:clip['end_sample']]) == clip['pcm_sha256']
            assert not pcm[clip['end_sample']:clip['end_sample'] + 2 * RATE].any()
        assert [x['id'] for x in spec['clips'][:count//2]] == [x['id'] for x in spec['clips'][count//2:]]
        for loud, quiet in zip(spec['clips'][:count//2], spec['clips'][count//2:]):
            x = pcm[loud['start_sample']:loud['end_sample']].astype(float)
            y = pcm[quiet['start_sample']:quiet['end_sample']].astype(float)
            assert np.max(np.abs(y - .1*x)) <= 1


def reports():
    a = {'variant': 'baseline', 'seed': 173, 'app_sha256': 'app', 'peak_rss_bytes': 100, 'cases': {}}
    for lang in ('en', 'el'):
        a['cases'][lang] = {'source_sha256': lang, 'decoded': [{'samples': 10, 'sha256': lang}],
            'segments': [{'text': 'speech', 'start': 0, 'end': 1}], 'warnings': [], 'provenance': {},
            'word_edits': {}, 'language': lang, 'bounded': []}
    b = copy.deepcopy(a)
    b['variant'] = 'candidate'
    for lang in ('en', 'el'):
        b['cases'][lang]['bounded'] = [{'frames': BLOCK_FRAMES+1, 'input_sha256': lang}]
    return a, b


@pytest.mark.parametrize('field,value', [('segments', []), ('source_sha256', 'wrong'),
    ('warnings', ['warning']), ('language', 'fr'), ('bounded', []),
    ('bounded', [{'frames': BLOCK_FRAMES, 'input_sha256': 'en'}]),
    ('bounded', [{'frames': BLOCK_FRAMES+1, 'input_sha256': 'wrong'}])])
def test_comparison_rejects_mismatch_or_unexercised_path(field, value):
    a, b = reports()
    assert compare(a, b)['screen_pass']
    b['cases']['en'][field] = value
    assert not compare(a, b)['screen_pass']


def test_comparison_requires_both_languages_and_same_app():
    a, b = reports()
    b['app_sha256'] = 'other'
    assert not compare(a, b)['screen_pass']
    a, b = reports()
    del b['cases']['el']
    assert not compare(a, b)['screen_pass']


def test_pure_qa_helpers_import_without_posix_resource(monkeypatch, tmp_path):
    import builtins
    import importlib.util
    from pathlib import Path

    original_import = builtins.__import__

    def without_resource(name, *args, **kwargs):
        if name == 'resource':
            raise ModuleNotFoundError("No module named 'resource'", name=name)
        return original_import(name, *args, **kwargs)

    monkeypatch.setattr(builtins, '__import__', without_resource)
    spec = importlib.util.spec_from_file_location('portable_asr_qa', Path(__file__).with_name('smoke_real_asr_quality.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    target = tmp_path / 'report.json'
    module.checkpoint(target, {'text': 'Ελληνικά'})
    assert 'Ελληνικά' in target.read_text(encoding='utf-8')
    assert len(module.sha256(target)) == 64
    assert module.word_edits('ένα δύο', 'ένα')['deletions'] == 1


def test_fixture_preparation_does_not_depend_on_platform_encoding(monkeypatch, tmp_path):
    from pathlib import Path

    original_read = Path.read_text

    def non_utf8_default(self, encoding=None, *args, **kwargs):
        return original_read(self, encoding or 'cp1252', *args, **kwargs)

    monkeypatch.setattr(Path, 'read_text', non_utf8_default)
    result = prepare(tmp_path / 'audio')
    assert any('\u0370' <= ch <= '\u03ff' for ch in result['el']['reference'])
    assert result['el']['decoded_sha256'] == 'f83ce9d2b46881519dc762a6abf4a03c0fc9b1a8cbe03ef5c2fa44f46b0f1fd3'
