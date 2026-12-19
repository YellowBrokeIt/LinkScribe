"""Clustering admission; no model, downloads or altered similarity thresholds."""
from dataclasses import replace
import importlib.util
from pathlib import Path
import sys

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import diarization as speaker

pytestmark = pytest.mark.skipif(importlib.util.find_spec("scipy") is None,
                                reason="optional speaker clustering dependency")


@pytest.mark.parametrize("vectors", [
    np.array([[1e30, 0], [1e30, 0]], dtype=np.float32),
    np.array([[1e30, 0]], dtype=np.float32),
    np.array([[1+1j, 0], [1+1j, 0]]),
    np.array([[True, False], [True, False]]),
    np.array([["x", "y"], ["x", "y"]]),
    np.array([[1, 0], [1, 0]], dtype=object),
])
def test_invalid_cluster_input_fails_before_distance_calculation(vectors, monkeypatch):
    import scipy.spatial.distance
    monkeypatch.setattr(scipy.spatial.distance, "pdist", lambda *_a, **_kw: pytest.fail("invalid embeddings reached distances"))
    with pytest.raises(speaker.DiarizationError, match="invalid embeddings"):
        speaker.cluster_windows(vectors, speaker.DiarizationConfig())


def test_cluster_capacity_before_norm_or_distances(monkeypatch):
    config = replace(speaker.DiarizationConfig(), max_windows=2)
    monkeypatch.setattr(np.linalg, "norm", lambda *_a, **_kw: pytest.fail("over-capacity input reached norm"))
    with pytest.raises(speaker.DiarizationError, match="Too many speaker windows"):
        speaker.cluster_windows(np.repeat(np.eye(2), 2, axis=0), config)


@pytest.mark.parametrize("dtype", [np.float32, np.float64, np.int64])
def test_healthy_cluster_preserves_returning_speaker_and_source(dtype):
    vectors = np.array([[1, 0], [0, 1], [1, 0], [0, 1]], dtype=dtype)
    original = vectors.copy()
    decisions, count = speaker.cluster_windows(vectors, speaker.DiarizationConfig())
    assert count == 2
    assert [row["speaker"] for row in decisions] == ["Speaker 1", "Speaker 2", "Speaker 1", "Speaker 2"]
    assert all(row["similarity"] == 1 and row["margin"] == 1 and row["reason"] is None for row in decisions)
    assert np.array_equal(vectors, original)


def test_empty_and_single_window_keep_insufficient_evidence():
    config = speaker.DiarizationConfig()
    assert speaker.cluster_windows(np.empty((0, 2)), config) == ([], 0)
    decisions, count = speaker.cluster_windows(np.array([[1., 0.]]), config)
    assert count == 0 and decisions[0]["reason"] == "insufficient_speaker_evidence"
