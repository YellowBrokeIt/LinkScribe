"""Temporary media ownership must agree with the case-insensitive downloader."""
from types import SimpleNamespace

import pytest
import app


@pytest.mark.parametrize("name", ["audio.wav", "Audio.WAV", "AUDIO.webm.part",
                                  "input.mp3", "INPUT.MP3", "Audio.wav.ytdl"])
def test_cleanup_removes_reserved_media_names(tmp_path, name):
    media = tmp_path / name
    media.write_bytes(b"temporary recording")
    unrelated = tmp_path / "audio-notes.txt"
    unrelated.write_bytes(b"keep")
    app._cleanup_job_inputs(SimpleNamespace(workdir=tmp_path))
    assert not media.exists()
    assert unrelated.read_bytes() == b"keep"


def test_cleanup_reports_reserved_directory_but_removes_other_media(tmp_path):
    unexpected = tmp_path / "Audio.WAV"
    unexpected.mkdir()
    sentinel = unexpected / "keep.txt"
    sentinel.write_bytes(b"keep")
    other = tmp_path / "INPUT.mp3.part"
    other.write_bytes(b"temporary recording")
    with pytest.raises(OSError):
        app._cleanup_job_inputs(SimpleNamespace(workdir=tmp_path))
    assert not other.exists()
    assert sentinel.read_bytes() == b"keep"
