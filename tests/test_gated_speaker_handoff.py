"""Exercise the optional gated speaker cache without contacting a model host."""
from functools import lru_cache
from pathlib import Path
import sys
from types import ModuleType, SimpleNamespace
import weakref

import pytest
import app
import enhancements as ai


@pytest.fixture
def caches(monkeypatch):
    """Use the production gated cache and analysis; only replace its native loader."""
    class Model:
        def __init__(self):
            self.cycle = self

        def __call__(self, path):
            return SimpleNamespace(speaker_diarization=[
                (SimpleNamespace(start=0.0, end=2.0), 'owned-speaker')])

    loads = []

    def load(model, *, token):
        assert model == 'pyannote/speaker-diarization-community-1'
        assert token == 'synthetic-not-an-access-token'
        model = Model()
        loads.append(weakref.ref(model))
        return model

    package = ModuleType('pyannote')
    module = ModuleType('pyannote.audio')
    module.Pipeline = SimpleNamespace(from_pretrained=load)
    package.audio = module
    monkeypatch.setitem(sys.modules, 'pyannote', package)
    monkeypatch.setitem(sys.modules, 'pyannote.audio', module)
    monkeypatch.setenv('HF_TOKEN', 'synthetic-not-an-access-token')
    monkeypatch.setenv('LINKSCRIBE_SPEAKER_BACKEND', 'pyannote')
    whisper, encoder, vad = (lru_cache(maxsize=1)(Model) for _ in range(3))
    monkeypatch.setattr(app, '_whisper_model', whisper)
    monkeypatch.setitem(sys.modules, 'diarization', SimpleNamespace(_encoder=encoder))
    monkeypatch.setitem(sys.modules, 'faster_whisper.vad', SimpleNamespace(get_vad_model=vad))
    ai._diarization_pipeline.cache_clear()
    try:
        yield whisper, encoder, vad, loads
    finally:
        ai._diarization_pipeline.cache_clear()
        for cache in (whisper, encoder, vad):
            cache.cache_clear()


def prime_gated():
    report = ai._pyannote_speaker_analysis(Path('owned.wav'))
    assert report['turns'] == [{'start': 0.0, 'end': 2.0, 'speaker': 'owned-speaker'}]


@pytest.mark.parametrize('speaker_timing', [False, True])
@pytest.mark.parametrize('timestamp_retry', [False, True])
def test_gated_pipeline_released_before_next_decode(monkeypatch, caches, speaker_timing, timestamp_retry):
    whisper, encoder, vad, loads = caches
    whisper_ref, encoder_ref, vad_ref = [weakref.ref(cache()) for cache in (whisper, encoder, vad)]
    prime_gated()
    prime_gated()
    assert len(loads) == 1  # Same backend retains its cache until the next audio phase.
    stop = app.ReadableError('controlled decode boundary')

    def decode(path, *, sampling_rate):
        assert ai._diarization_pipeline.cache_info().currsize == 0
        assert all(ref() is None for ref in loads)
        assert encoder_ref() is None
        assert whisper_ref() is not None and vad_ref() is not None
        raise stop

    monkeypatch.setattr(app, '_decode_bounded_audio', decode)
    with pytest.raises(app.ReadableError) as caught:
        app._recognize(Path('owned.wav'), 'en', 'small', speaker_timing=speaker_timing,
                       timestamp_retry=timestamp_retry)
    assert caught.value is stop
    prime_gated()
    assert len(loads) == 2  # A subsequent authorized speaker job can reload.
    with pytest.raises(app.ReadableError) as caught:
        app._recognize(Path('owned.wav'), 'el', 'small')
    assert caught.value is stop


def test_recognizer_only_keeps_speakers_and_all_audio_release_clears_them(caches):
    whisper, encoder, vad, loads = caches
    refs = [weakref.ref(cache()) for cache in (whisper, encoder, vad)]
    prime_gated()
    app._release_audio_models(recognizer_only=True)
    assert refs[0]() is None and all(ref() is not None for ref in refs[1:] + loads)
    prime_gated()
    assert len(loads) == 1
    app._release_audio_models()
    assert all(ref() is None for ref in refs + loads)
    assert ai._diarization_pipeline.cache_info().currsize == 0


@pytest.mark.parametrize('kind', ['el', 'summary'])
def test_gated_pipeline_released_before_text_enhancement(monkeypatch, caches, kind):
    whisper, encoder, vad, loads = caches
    refs = [weakref.ref(cache()) for cache in (whisper, encoder, vad)]
    prime_gated()
    saved = []
    source = [{'start': 0.0, 'end': 2.0, 'text': 'Owned source.'}]

    def released():
        assert all(ref() is None for ref in refs + loads)
        assert ai._diarization_pipeline.cache_info().currsize == 0

    def translate(segments, target, **kwargs):
        released()
        return [{**segment, 'text': 'Κείμενο.'} for segment in segments]

    def summarize(segments, **kwargs):
        released()
        return {'summary': 'Owned source.', 'key_points': ['Owned source.'],
                'chapters': [{'start': 0.0, 'title': 'Source'}]}

    monkeypatch.setattr(app, '_set', lambda *args, **kwargs: None)
    monkeypatch.setattr(app, '_write_exports', lambda *args, **kwargs: saved.append(args))
    monkeypatch.setattr(app, 'translate_segments', translate)
    monkeypatch.setattr(app, 'summarize_segments', summarize)
    app._enhance_and_save('owned', source, 'en', 'local_audio_ai', None, False,
                          'el' if kind == 'el' else 'none', kind == 'summary')
    assert len(saved) == 1
    assert saved[0][1] == source
    assert saved[0][6] == {}  # No optional warning should mask a retained model.
    assert saved[0][4] if kind == 'el' else saved[0][5]
