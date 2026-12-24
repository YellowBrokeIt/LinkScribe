"""Reject malformed encoder output rather than assign rows to the wrong windows."""
from contextlib import nullcontext
import sys
from types import SimpleNamespace

import numpy as np
import pytest

import diarization as speaker


class ArrayTensor:
    def __init__(self, value):
        self.value = np.asarray(value)

    def detach(self):
        return self

    def cpu(self):
        return self

    def numpy(self):
        return self.value


@pytest.fixture
def fake_torch(monkeypatch):
    threads = [5]
    module = SimpleNamespace(
        float32=np.float32, zeros=np.zeros, from_numpy=np.asarray,
        tensor=np.asarray, inference_mode=nullcontext,
        get_num_threads=lambda: threads[0],
        set_num_threads=lambda n: threads.__setitem__(0, n),
    )
    monkeypatch.setitem(sys.modules, "torch", module)
    return threads


def run_encoder(monkeypatch, outputs, *, count=2, tensor=ArrayTensor):
    calls = []
    outputs = iter(outputs)

    def encode_batch(waveforms, lengths):
        calls.append((np.asarray(waveforms).copy(), np.asarray(lengths).copy()))
        return tensor(next(outputs))

    monkeypatch.setattr(speaker, "_encoder", lambda _: SimpleNamespace(encode_batch=encode_batch))
    audio = np.arange(12, dtype=np.float32)
    windows = [{"start": 0, "end": 4}, {"start": 4, "end": 7}, {"start": 7, "end": 12}][:count]
    config = SimpleNamespace(cpu_threads=2, embedding_batch_size=2)
    rows = speaker.embed_windows(audio, windows, config, "unused")
    return rows, calls


@pytest.mark.parametrize("shape", [(1, 2, 3), (2, 2, 3), (6,), (3, 2), (2, 3, 1), (2, 1, 0)])
def test_invalid_batch_geometry(monkeypatch, fake_torch, shape):
    with pytest.raises(speaker.DiarizationError, match="batch shape or type"):
        run_encoder(monkeypatch, [np.ones(shape, dtype=np.float32)])
    assert fake_torch == [5]


@pytest.mark.parametrize("dtype", [np.int32, np.complex64])
def test_non_float_embeddings(monkeypatch, fake_torch, dtype):
    with pytest.raises(speaker.DiarizationError, match="batch shape or type"):
        run_encoder(monkeypatch, [np.ones((2, 3), dtype=dtype)])
    assert fake_torch == [5]


@pytest.mark.parametrize("value", [0.0, np.inf, np.nan, 3e38])
def test_invalid_embedding_norm(monkeypatch, fake_torch, value):
    with np.errstate(over="ignore", invalid="ignore"):
        with pytest.raises(speaker.DiarizationError, match="invalid embeddings"):
            run_encoder(monkeypatch, [np.full((2, 3), value, dtype=np.float32)])
    assert fake_torch == [5]


def test_embedding_width_cannot_change_between_batches(monkeypatch, fake_torch):
    with pytest.raises(speaker.DiarizationError, match="batch shape or type"):
        run_encoder(monkeypatch, [np.ones((2, 1, 3), dtype=np.float32),
                                  np.ones((1, 2), dtype=np.float32)], count=3)
    assert fake_torch == [5]


def test_no_windows_does_not_load_model(monkeypatch, fake_torch):
    monkeypatch.setattr(speaker, "_encoder", lambda _: pytest.fail("no model needed"))
    with pytest.raises(speaker.DiarizationError, match="No acoustic windows"):
        speaker.embed_windows(np.zeros(4, dtype=np.float32), [],
                              SimpleNamespace(cpu_threads=2, embedding_batch_size=2), "unused")
    assert fake_torch == [5]


@pytest.mark.parametrize("singleton", [False, True])
def test_valid_batches_preserve_order_and_padding(monkeypatch, fake_torch, singleton):
    first = np.array([[3, 4], [0, 2]], dtype=np.float32)
    last = np.array([[5, 0]], dtype=np.float32)
    if singleton:
        first, last = first[:, None, :], last[:, None, :]
    rows, calls = run_encoder(monkeypatch, [first, last], count=3)
    np.testing.assert_array_equal(rows, np.array([[.6, .8], [0, 1], [1, 0]], dtype=np.float32))
    np.testing.assert_array_equal(calls[0][0], [[0, 1, 2, 3], [4, 5, 6, 0]])
    np.testing.assert_array_equal(calls[0][1], [1, .75])
    np.testing.assert_array_equal(calls[1][0], [[7, 8, 9, 10, 11]])
    assert fake_torch == [5]


def test_real_cpu_tensor_adapter_if_installed(monkeypatch):
    torch = pytest.importorskip("torch")
    before = torch.get_num_threads()
    rows, calls = run_encoder(monkeypatch, [np.array([[[3, 4]], [[0, 2]]], dtype=np.float32)],
                              tensor=torch.from_numpy)
    np.testing.assert_array_equal(rows, np.array([[.6, .8], [0, 1]], dtype=np.float32))
    np.testing.assert_array_equal(calls[0][1], [1, .75])
    assert torch.get_num_threads() == before
