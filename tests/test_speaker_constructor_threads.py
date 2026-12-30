"""The configured CPU thread count covers model construction, not only inference."""
import sys
from types import SimpleNamespace

import numpy as np
import pytest

import diarization as speaker


def test_failed_encoder_construction_runs_under_thread_budget_and_restores(monkeypatch, tmp_path):
    # Base CI need not install the optional native packages to check ownership.
    current = 5
    events = []

    def set_threads(value):
        nonlocal current
        current = value
        events.append(('set', value))

    def construct(path):
        assert path == str(tmp_path)
        events.append(('construct', current))
        raise RuntimeError('model construction failed')

    monkeypatch.setitem(sys.modules, 'torch', SimpleNamespace(
        get_num_threads=lambda: current, set_num_threads=set_threads))
    monkeypatch.setattr(speaker, '_encoder', construct)
    with pytest.raises(RuntimeError, match='model construction failed'):
        speaker.embed_windows(np.zeros(16000, dtype=np.float32),
                              [{'start': 0, 'end': 16000}],
                              speaker.DiarizationConfig(cpu_threads=2), tmp_path)
    assert events == [('set', 2), ('construct', 2), ('set', 5)]
    assert current == 5


@pytest.mark.parametrize('fail_at', [None, 'constructor', 'inference'])
def test_native_torch_thread_scope_with_controlled_encoder(monkeypatch, tmp_path, fail_at):
    torch = pytest.importorskip('torch')
    original = torch.get_num_threads()
    observed = []

    class Encoder:
        def encode_batch(self, waveforms, lengths):
            observed.append(('inference', torch.get_num_threads()))
            if fail_at == 'inference':
                raise RuntimeError('controlled inference failure')
            # Real Torch CPU tensor operations; not a pretrained model.
            return torch.stack((waveforms.mean(dim=1), lengths), dim=1)

    def construct(path):
        observed.append(('constructor', torch.get_num_threads()))
        if fail_at == 'constructor':
            raise RuntimeError('controlled constructor failure')
        return Encoder()

    monkeypatch.setattr(speaker, '_encoder', construct)
    try:
        torch.set_num_threads(4)
        args = (np.ones(32000, dtype=np.float32),
                [{'start': 0, 'end': 16000}, {'start': 16000, 'end': 32000}],
                speaker.DiarizationConfig(cpu_threads=2, embedding_batch_size=1), tmp_path)
        if fail_at:
            with pytest.raises(RuntimeError, match=f'controlled {fail_at} failure'):
                speaker.embed_windows(*args)
        else:
            result = speaker.embed_windows(*args)
            assert result.shape == (2, 2)
            np.testing.assert_allclose(np.linalg.norm(result, axis=1), [1, 1])
        expected = [('constructor', 2)]
        if fail_at != 'constructor':
            expected += [('inference', 2)] * (1 if fail_at else 2)
        assert observed == expected
        assert torch.get_num_threads() == 4
    finally:
        torch.set_num_threads(original)
