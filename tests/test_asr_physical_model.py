"""Test the requested model reaches the actual recognition adapter and controls."""
import hashlib
import json
import sys
from types import SimpleNamespace

import numpy as np
import pytest
from qa_asr_physical import run


@pytest.mark.parametrize('size', ['small', 'large-v3'])
@pytest.mark.parametrize('variant', ['baseline', 'physical'])
def test_model_binding(tmp_path, monkeypatch, size, variant):
    calls = []
    monkeypatch.setattr(sys, "path", sys.path.copy())
    audio = np.ones(16000, dtype=np.float32)
    def digest(a):
        return hashlib.sha256(a.tobytes()).hexdigest()
    def sha256(p):
        return hashlib.sha256(p.read_bytes()).hexdigest()
    def checkpoint(p, data):
        p.write_text(json.dumps(data))
    def load(model):
        calls.append(('load', model))
        return engine
    def native(a, **kwargs):
        return (x for x in ()), SimpleNamespace(language='en')
    engine = SimpleNamespace(transcribe=native)
    class ReadableError(Exception):
        pass
    def recognize(path, lang, model):
        calls.append(('recognize', model))
        if path.name.startswith(('silence-', 'noise-')):
            raise ReadableError('No spoken words were detected in this recording.')
        a = app._decode_bounded_audio(path)
        gen, info = engine.transcribe(a, vad_filter=False, condition_on_previous_text=False, language=None)
        list(gen)
        return SimpleNamespace(language=info.language, segments=[{'text': 'speech'}])
    app = SimpleNamespace(_whisper_model=load, _decode_bounded_audio=lambda p: audio,
                          _bounded_asr_interval=lambda a,b,d: (a,b), _recognize=recognize,
                          ReadableError=ReadableError)
    monkeypatch.setitem(sys.modules, 'app', app)
    monkeypatch.setitem(sys.modules, 'ctranslate2', SimpleNamespace(set_random_seed=lambda seed: None))
    monkeypatch.setitem(sys.modules, 'resource', SimpleNamespace(RUSAGE_SELF=0, getrusage=lambda _: SimpleNamespace(ru_maxrss=1)))
    monkeypatch.setitem(sys.modules, 'qa_bounded_mel_speech', SimpleNamespace(digest=digest, SEED=173))
    monkeypatch.setitem(sys.modules, 'smoke_real_asr_quality', SimpleNamespace(checkpoint=checkpoint, sha256=sha256, word_edits=lambda a,b: {}))
    wav = tmp_path / 'en.wav'
    wav.write_bytes(b'fixture')
    (tmp_path / 'inputs.json').write_text(json.dumps({'en': {'sha256': sha256(wav), 'samples': len(audio), 'decoded_sha256': digest(audio), 'reference': 'speech'}}))
    run(tmp_path, tmp_path, variant, size)
    report = json.loads((tmp_path / (variant + '.json')).read_text())
    assert report['model_size'] == size
    assert calls == [('load', size)] + [('recognize', size)] * 3
    assert len(report['cases']['en']['native_windows']) == (1 if variant == 'physical' else 0)
    assert all('error' in report['controls'][key] for key in ('silence', 'noise'))
