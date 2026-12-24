"""Unknown-length transfers must stop at an observed size breach, not at EOF."""
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest
import app
from sources import parse_source


@pytest.mark.parametrize('wrapped', ['direct', 'wrapped', 'swallowed'])
def test_oversize_progress_stops_transfer_and_cleans_partial(monkeypatch, tmp_path, wrapped):
    source = parse_source('https://www.dailymotion.com/video/xbvubxi')
    job = app.Job('d' * 32, tmp_path, source.url)
    monkeypatch.setattr(app, 'jobs', {job.id: job})
    monkeypatch.setattr(app, 'MAX_BYTES', 8)
    keep = tmp_path / 'keep.txt'
    keep.write_text('unrelated')
    events = []

    class Downloader:
        def __init__(self, options):
            self.hooks = options.get('progress_hooks', [])

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def extract_info(self, url, download=False):
            assert not download and url == source.url
            return {'id': source.video_id, 'duration': 1}

        def process_ie_result(self, info, download=True):
            assert download
            partial = tmp_path / 'audio.webm.part'
            partial.write_bytes(b'123456789')
            try:
                for hook in self.hooks:
                    hook({'status': 'downloading', 'downloaded_bytes': 9, 'total_bytes': None})
            except Exception as exc:
                events.append('aborted')
                if wrapped == 'wrapped':
                    raise RuntimeError('private transport details') from exc
                if wrapped == 'direct':
                    raise
                return info  # An adapter could swallow the hook exception.
            events.append('continued')
            partial.rename(tmp_path / 'audio.webm')
            return info

    monkeypatch.setitem(sys.modules, 'yt_dlp', SimpleNamespace(YoutubeDL=Downloader))
    app._guarded_worker(job.id, app._download_source_audio, source)
    assert events == ['aborted']
    assert job.status == 'error' and '150 MB' in job.error
    assert 'private transport details' not in job.error
    assert not list(tmp_path.glob('audio.*')) and keep.read_text() == 'unrelated'


@pytest.mark.parametrize('progress', [
    {'status': 'downloading', 'downloaded_bytes': 8, 'total_bytes_estimate': 999},
    {'status': 'finished', 'downloaded_bytes': 8},
    {'status': 'downloading', 'downloaded_bytes': None},
    {'status': 'error', 'downloaded_bytes': 999},
    {'status': 'other', 'downloaded_bytes': 999},
])
def test_no_rejection_of_estimates_unknown_counts_or_exact_limit(monkeypatch, tmp_path, progress):
    source = parse_source('https://www.dailymotion.com/video/xbvubxi')
    job = app.Job('e' * 32, tmp_path, source.url)
    monkeypatch.setattr(app, 'jobs', {job.id: job})
    monkeypatch.setattr(app, 'MAX_BYTES', 8)

    class Downloader:
        def __init__(self, options):
            self.hooks = options.get('progress_hooks', [])

        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def extract_info(self, url, download=False):
            return {'id': source.video_id, 'title': 'Owned', 'duration': 1}

        def process_ie_result(self, info, download=True):
            for hook in self.hooks:
                hook(progress)
            (tmp_path / 'audio.webm').write_bytes(b'12345678')
            return info

    monkeypatch.setitem(sys.modules, 'yt_dlp', SimpleNamespace(YoutubeDL=Downloader))
    path, title = app._download_source_audio(job.id, source)
    assert path.read_bytes() == b'12345678' and title == 'Owned'
