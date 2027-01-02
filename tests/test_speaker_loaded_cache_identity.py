"""Bind speaker report hashes to the cache observed by the loaded encoder."""
import hashlib
import sys
from types import SimpleNamespace

import numpy as np
import pytest

import diarization as speaker


@pytest.fixture
def backend(monkeypatch, tmp_path):
    torch = pytest.importorskip('torch')
    checkpoint = tmp_path / 'embedding_model.ckpt'
    control = SimpleNamespace(constructs=0, calls=0, on_load=None, on_encode=None)
    original_threads = torch.get_num_threads()

    class Encoder:
        @classmethod
        def from_hparams(cls, **kwargs):
            control.constructs += 1
            if not checkpoint.exists():
                checkpoint.write_bytes(b'original model')
            if control.on_load:
                control.on_load()
            return cls()

        def encode_batch(self, waveforms, lengths):
            control.calls += 1
            if control.on_encode:
                control.on_encode()
            return torch.stack((waveforms.mean(dim=1), lengths), dim=1)

    monkeypatch.setitem(sys.modules, 'speechbrain.inference.speaker', SimpleNamespace(EncoderClassifier=Encoder))
    monkeypatch.setitem(sys.modules, 'speechbrain.utils.fetching', SimpleNamespace(
        FetchConfig=lambda **kwargs: kwargs, LocalStrategy=SimpleNamespace(COPY='copy')))
    monkeypatch.setattr(speaker, 'decode_mono', lambda *_: np.ones(80000, dtype=np.float32))
    monkeypatch.setattr(speaker, 'speech_regions', lambda *_: [{'start': 0, 'end': 80000}])
    speaker._encoder.cache_clear()
    yield control, checkpoint, torch, original_threads
    speaker._encoder.cache_clear()
    torch.set_num_threads(original_threads)


def run(tmp_path):
    return speaker.diarize_audio(tmp_path / 'owned.wav', cache_dir=tmp_path,
                                 config=speaker.DiarizationConfig(embedding_batch_size=1))


def test_first_download_and_unchanged_cached_encoder_report_original_hash(backend, tmp_path):
    control, checkpoint, torch, original_threads = backend
    expected = hashlib.sha256(b'original model').hexdigest()
    for _ in range(2):
        report = run(tmp_path)
        assert report['model']['sha256'] == {checkpoint.name: expected}
        assert report['speaker_count'] == 1 and report['turns'][0]['speaker'] == 'Speaker 1'
        assert torch.get_num_threads() == original_threads
    assert control.constructs == 1 and control.calls > 1
    assert speaker._encoder.cache_info().currsize == 1


@pytest.mark.parametrize('change', ['replace', 'modify', 'remove', 'add'])
def test_changed_cache_cannot_relabel_a_reused_encoder(backend, tmp_path, change):
    control, checkpoint, torch, original_threads = backend
    run(tmp_path)
    calls = control.calls
    if change == 'replace':
        replacement = tmp_path / 'replacement.tmp'
        replacement.write_bytes(b'other model')
        replacement.replace(checkpoint)
    elif change == 'modify':
        checkpoint.write_bytes(b'other model')
    elif change == 'remove':
        checkpoint.unlink()
    else:
        (tmp_path / 'added.yaml').write_bytes(b'other config')
    with pytest.raises(speaker.DiarizationError, match='changed after model loading'):
        run(tmp_path)
    assert control.calls == calls and torch.get_num_threads() == original_threads
    assert speaker._encoder.cache_info().currsize == 0
    report = run(tmp_path)
    assert control.constructs == 2
    assert report['model']['sha256'][checkpoint.name] == hashlib.sha256(checkpoint.read_bytes()).hexdigest()


def test_existing_checkpoint_replacement_during_constructor_is_not_admitted(backend, tmp_path):
    control, checkpoint, torch, original_threads = backend
    checkpoint.write_bytes(b'original model')
    control.on_load = lambda: checkpoint.write_bytes(b'other model')
    with pytest.raises(speaker.DiarizationError, match='changed during model loading'):
        run(tmp_path)
    assert not control.calls and torch.get_num_threads() == original_threads
    assert speaker._encoder.cache_info().currsize == 0


def test_replacement_during_tensor_inference_rejects_result(backend, tmp_path):
    control, checkpoint, torch, original_threads = backend
    control.on_encode = lambda: checkpoint.write_bytes(b'other model')
    with pytest.raises(speaker.DiarizationError, match='changed after model loading'):
        run(tmp_path)
    assert control.calls > 0 and torch.get_num_threads() == original_threads
    assert speaker._encoder.cache_info().currsize == 0


def test_later_clustering_cannot_replace_the_reported_model_hash(backend, tmp_path, monkeypatch):
    control, checkpoint, _, _ = backend
    original_cluster = speaker.cluster_windows

    def cluster(*args):
        checkpoint.write_bytes(b'other model')
        return original_cluster(*args)

    monkeypatch.setattr(speaker, 'cluster_windows', cluster)
    report = run(tmp_path)
    assert report['model']['sha256'][checkpoint.name] == hashlib.sha256(b'original model').hexdigest()
    assert checkpoint.read_bytes() == b'other model'
