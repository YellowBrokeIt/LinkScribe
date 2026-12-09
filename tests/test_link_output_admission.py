"""Exercise the downloader's filesystem output contract without provider access."""
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
import app
from sources import parse_source


@pytest.fixture
def download(monkeypatch, tmp_path):
    directory = tmp_path / "job"
    directory.mkdir()
    source = parse_source("https://vimeo.com/19934655")
    calls = []
    plan = SimpleNamespace(write=lambda d: (d / "audio.wav").write_bytes(b"new audio"))

    class Downloader:
        def __init__(self, options):
            self.output = Path(options["outtmpl"]).parent

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def extract_info(self, url, download=False):
            calls.append("metadata")
            return {"id": source.video_id, "title": "Recording"}

        def process_ie_result(self, metadata, download=True):
            calls.append("download")
            plan.write(self.output)

    monkeypatch.setitem(sys.modules, "yt_dlp", SimpleNamespace(YoutubeDL=Downloader))
    monkeypatch.setattr(app, "jobs", {"job": SimpleNamespace(workdir=directory)})
    return SimpleNamespace(directory=directory, root=tmp_path, calls=calls, plan=plan,
                           run=lambda: app._download_source_audio("job", source))


def _symlink(link, target, *, directory=False):
    try:
        link.symlink_to(target, target_is_directory=directory)
    except (OSError, NotImplementedError):
        pytest.skip("Filesystem does not permit symbolic links")


@pytest.mark.parametrize("name", ["audio.wav", "audio.wav.part", "Audio.MP4"])
def test_existing_media_is_not_reused(download, name):
    path = download.directory / name
    path.write_bytes(b"old recording")
    with pytest.raises(app.ReadableError, match="existing temporary audio"):
        download.run()
    assert download.calls == []
    assert path.read_bytes() == b"old recording"


def test_linked_directory_never_written(download):
    outside = download.root / "outside"
    outside.mkdir()
    download.directory.rmdir()
    _symlink(download.directory, outside, directory=True)
    with pytest.raises(app.ReadableError, match="not a regular directory"):
        download.run()
    assert download.calls == []
    assert not list(outside.iterdir())


def test_existing_output_link_never_written(download):
    outside = download.root / "recording.wav"
    outside.write_bytes(b"keep")
    _symlink(download.directory / "audio.wav", outside)
    with pytest.raises(app.ReadableError, match="existing temporary audio"):
        download.run()
    assert download.calls == []
    assert outside.read_bytes() == b"keep"


def test_empty_output_rejected(download):
    download.plan.write = lambda d: (d / "audio.wav").touch()
    with pytest.raises(app.ReadableError, match="empty"):
        download.run()


def test_multiple_outputs_rejected(download):
    def write(d):
        (d / "audio.wav").write_bytes(b"one")
        (d / "audio.mp4").write_bytes(b"another recording")
    download.plan.write = write
    with pytest.raises(app.ReadableError, match="Multiple downloaded media"):
        download.run()


def test_linked_output_rejected(download):
    outside = download.root / "recording.wav"
    outside.write_bytes(b"keep")
    download.plan.write = lambda d: _symlink(d / "audio.wav", outside)
    with pytest.raises(app.ReadableError, match="not a regular file"):
        download.run()
    assert outside.read_bytes() == b"keep"


def test_directory_output_rejected(download):
    download.plan.write = lambda d: (d / "audio.wav").mkdir()
    with pytest.raises(app.ReadableError, match="not a regular file"):
        download.run()


def test_no_output_rejected(download):
    download.plan.write = lambda d: None
    with pytest.raises(app.ReadableError, match="No usable audio"):
        download.run()


def test_size_limit_still_applies(download, monkeypatch):
    monkeypatch.setattr(app, "MAX_BYTES", 3)
    with pytest.raises(app.ReadableError, match="over 150 MB"):
        download.run()


def test_normal_output_with_unrelated_file(download):
    export = download.directory / "transcript.txt"
    export.write_bytes(b"saved transcript")
    path, title = download.run()
    assert path.read_bytes() == b"new audio" and title == "Recording"
    assert export.read_bytes() == b"saved transcript"
    assert download.calls == ["metadata", "download"]


def test_downloader_skip_cannot_return_previous_recording(download):
    previous = download.directory / "audio.wav"
    previous.write_bytes(b"old recording")
    download.plan.write = lambda d: None  # non-overwriting downloader skips existing file
    with pytest.raises(app.ReadableError, match="existing temporary audio"):
        download.run()
    assert download.calls == []
    assert previous.read_bytes() == b"old recording"
