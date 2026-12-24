"""A downloader must return the final output, not a leftover format fragment."""
import sys
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize("names,expected", [
    (["audio.m4a"], None),
    (["audio.MP4"], None),
    (["AUDIO.webm"], None),
    (["audio.wav", "audio.wav.part"], None),
    (["audio.f140.m4a"], "final audio filename"),
    (["audio.part.mp4"], "final audio filename"),
    (["audio..webm"], "final audio filename"),
    (["AUDIO.f251.WEBM"], "final audio filename"),
    (["audio.m4a", "audio.f140.m4a"], "Multiple downloaded media files"),
    (["audio.m4a", "audio.webm"], "Multiple downloaded media files"),
    (["audio.wav.part"], "No usable audio stream"),
    ([], "No usable audio stream"),
])
def test_final_download_filename(monkeypatch, tmp_path, names, expected):
    import app

    source = SimpleNamespace(provider="dailymotion", video_id="xbvubxi",
                             url="https://www.dailymotion.com/video/xbvubxi")
    monkeypatch.setattr(app, "jobs", {"owned-job": SimpleNamespace(workdir=tmp_path)})
    calls = []
    metadata = {"id": source.video_id, "title": "Owned test", "duration": 1}

    class Downloader:
        def __init__(self, options):
            assert options["outtmpl"] == str(tmp_path / "audio.%(ext)s")
            assert options["overwrites"] is False

        def __enter__(self):
            return self

        def __exit__(self, *_):
            return False

        def extract_info(self, url, download):
            assert url == source.url and download is False
            calls.append("metadata")
            return metadata

        def process_ie_result(self, info, download):
            assert info is metadata and download is True
            calls.append("download")
            for name in names:
                (tmp_path / name).write_bytes(b"owned fixture, not native media")

    monkeypatch.setitem(sys.modules, "yt_dlp", SimpleNamespace(YoutubeDL=Downloader))
    if expected is None:
        path, title = app._download_source_audio("owned-job", source)
        assert path == tmp_path / names[0] and title == "Owned test"
        assert path.read_bytes() == b"owned fixture, not native media"
    else:
        with pytest.raises(app.ReadableError, match=expected):
            app._download_source_audio("owned-job", source)
    assert calls == ["metadata", "download"]
