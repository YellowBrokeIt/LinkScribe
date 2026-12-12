"""Reject contradictory resolved video metadata before downloading media."""
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
import app
from sources import parse_source


@pytest.fixture
def download(monkeypatch, tmp_path):
    calls = []
    source = parse_source("https://vimeo.com/19934655")
    info = {"id": source.video_id, "title": "Recording", "duration": 12, "filesize": 7}

    class Downloader:
        def __init__(self, options):
            self.options = options

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def extract_info(self, url, download=False):
            calls.append(("metadata", url, download))
            return info

        def process_ie_result(self, metadata, download=True):
            assert metadata is info and download is True
            calls.append(("download",))
            Path(self.options["outtmpl"].replace("%(ext)s", "wav")).write_bytes(b"fixture")

    monkeypatch.setitem(sys.modules, "yt_dlp", SimpleNamespace(YoutubeDL=Downloader))
    monkeypatch.setattr(app, "jobs", {"job": SimpleNamespace(workdir=tmp_path)})
    return SimpleNamespace(info=info, calls=calls, source=source,
                           run=lambda: app._download_source_audio("job", source), directory=tmp_path)


@pytest.mark.parametrize("metadata, message", [
    ({"id": "19934656"}, "identity"),
    ({"id": ""}, "identity"),
    ({"duration": float("nan")}, "invalid media"),
    ({"duration": -1}, "invalid media"),
    ({"duration": True}, "invalid media"),
    ({"duration": "12"}, "invalid media"),
    ({"filesize": float("nan")}, "invalid media"),
    ({"filesize": -1}, "invalid media"),
    ({"filesize": False}, "invalid media"),
    ({"filesize_approx": float("inf")}, "invalid media"),
    ({"filesize_approx": -1}, "invalid media"),
    ({"duration": app.MAX_SECONDS + 1}, "2-hour"),
    ({"filesize": app.MAX_BYTES + 1}, "150 MB"),
    ({"filesize": None, "filesize_approx": app.MAX_BYTES + 1}, "150 MB"),
])
def test_invalid_metadata_never_downloads(download, metadata, message):
    download.info.update(metadata)
    with pytest.raises(app.ReadableError, match=message):
        download.run()
    assert download.calls == [("metadata", download.source.url, False)]
    assert not list(download.directory.iterdir())


@pytest.mark.parametrize("metadata", [
    {}, {"id": None}, {"duration": None, "filesize": None},
    {"duration": 0, "filesize": 0, "filesize_approx": 7},
    {"duration": app.MAX_SECONDS, "filesize": app.MAX_BYTES},
    {"filesize": 7, "filesize_approx": app.MAX_BYTES + 1},
])
def test_valid_or_unknown_metadata_keeps_existing_download(download, metadata):
    download.info.update(metadata)
    path, title = download.run()
    assert path.read_bytes() == b"fixture" and title == "Recording"
    assert download.calls == [("metadata", download.source.url, False), ("download",)]


def test_absent_optional_metadata_keeps_existing_download(download):
    for key in ("id", "duration", "filesize"):
        download.info.pop(key)
    assert download.run()[0].read_bytes() == b"fixture"
