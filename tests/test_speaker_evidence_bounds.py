"""Bound speaker provenance reads and reject incomplete acoustic window evidence."""
import hashlib
from pathlib import Path

import pytest

import diarization as speaker


def decision(label):
    return {"speaker": label, "similarity": 0.8, "margin": 0.2, "reason": None}


def geometry():
    return ([{"start": 0, "end": 80000}],
            [{"start": 0, "end": 40000, "region": 0},
             {"start": 40000, "end": 80000, "region": 0}])


@pytest.mark.parametrize("count", [1, 3])
def test_incomplete_or_extra_decisions_cannot_extend_a_label(count):
    regions, windows = geometry()
    with pytest.raises(speaker.DiarizationError, match="cover the acoustic windows"):
        speaker.make_turns(regions, windows, [decision("Speaker 1")] * count)


@pytest.mark.parametrize("index", [-1, 1, True])
def test_invalid_window_region_cannot_silently_drop_evidence(index):
    regions, windows = geometry()
    windows[1]["region"] = index
    with pytest.raises(speaker.DiarizationError, match="invalid speech region"):
        speaker.make_turns(regions, windows, [decision("Speaker 1"), decision("Speaker 2")])


def test_valid_two_voice_boundaries_unchanged():
    regions, windows = geometry()
    turns = speaker.make_turns(regions, windows, [decision("Speaker 1"), decision("Speaker 2")])
    assert [(t["start"], t["end"], t["speaker"]) for t in turns] == [
        (0, 2.5, "Speaker 1"), (2.5, 5, "Speaker 2")]
    assert speaker.make_turns([], [], []) == []


@pytest.fixture
def silent_backend(monkeypatch):
    monkeypatch.setattr(speaker, "decode_mono", lambda *_: [0] * 16000)
    monkeypatch.setattr(speaker, "speech_regions", lambda *_: [])
    monkeypatch.setattr(speaker, "make_windows", lambda *_: ([], []))
    monkeypatch.setattr(speaker, "embed_windows", lambda *_: pytest.fail("silence must not load a model"))


def test_fingerprints_stream_actual_files_and_preserve_hashes(tmp_path, monkeypatch, silent_backend):
    payload = (bytes(range(256)) * 8193) + b"tail"
    (tmp_path / "embedding.ckpt").write_bytes(payload)
    (tmp_path / "hyperparams.yaml").write_bytes(b"model: example\n")
    (tmp_path / "empty.ckpt").touch()
    (tmp_path / "unrelated.txt").write_bytes(b"not part of model provenance")
    (tmp_path / "directory.ckpt").mkdir()
    expected = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
                for p in tmp_path.iterdir() if p.is_file() and p.suffix in {".ckpt", ".yaml"}}
    original_open = Path.open
    sizes = []

    class BoundedReader:
        def __init__(self, source):
            self.source = source
        def __enter__(self):
            return self
        def __exit__(self, *exc):
            self.source.close()
        def fileno(self):
            return self.source.fileno()
        def read(self, size=-1):
            assert 0 < size <= 1024 * 1024, "unbounded model fingerprint read"
            sizes.append(size)
            return self.source.read(size)

    def bounded_open(path, *args, **kwargs):
        source = original_open(path, *args, **kwargs)
        if path.parent == tmp_path and path.suffix in {".ckpt", ".yaml"}:
            return BoundedReader(source)
        return source

    monkeypatch.setattr(Path, "open", bounded_open)
    result = speaker.diarize_audio(tmp_path / "silence.wav", cache_dir=tmp_path)
    assert result["model"]["sha256"] == expected
    assert len(sizes) >= 7
    assert result["turns"] == [] and result["speaker_count"] == 0


def test_fingerprint_read_error_is_a_readable_optional_failure(tmp_path, monkeypatch, silent_backend):
    checkpoint = tmp_path / "embedding.ckpt"
    checkpoint.write_bytes(b"checkpoint")
    original_open = Path.open

    def failed_open(path, *args, **kwargs):
        if path == checkpoint:
            raise OSError("simulated unreadable model")
        return original_open(path, *args, **kwargs)

    monkeypatch.setattr(Path, "open", failed_open)
    with pytest.raises(speaker.DiarizationError, match="Cannot read cached speaker model files"):
        speaker.diarize_audio(tmp_path / "silence.wav", cache_dir=tmp_path)
