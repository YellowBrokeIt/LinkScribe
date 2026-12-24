"""Exercise real yt-dlp callbacks on locally generated, owned WAV media.

Only provider metadata is substituted; the HTTP transfer and native
download processing are real. No external provider access is attempted.
"""
import io
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import wave

import pytest
import app
from sources import parse_source


@pytest.mark.parametrize("oversize", [False, True])
def test_native_unknown_length_transfer(monkeypatch, tmp_path, oversize):
    import yt_dlp

    data = io.BytesIO()
    with wave.open(data, "wb") as recording:
        recording.setnchannels(1)
        recording.setsampwidth(2)
        recording.setframerate(16000)
        recording.writeframes(b"\x00\x00" * 131072)
    payload = data.getvalue()

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path != "/owned.wav":
                self.send_error(404)
                return
            self.send_response(200)
            self.send_header("Content-Type", "audio/wav")
            # Deliberately omit Content-Length; EOF terminates the HTTP body.
            self.end_headers()
            try:
                for offset in range(0, len(payload), 4096):
                    self.wfile.write(payload[offset:offset + 4096])
            except (BrokenPipeError, ConnectionResetError):
                pass

        def log_message(self, *_):
            pass

    source = parse_source("https://www.dailymotion.com/video/xbvubxi")
    job = app.Job("f" * 32, tmp_path, source.url)
    monkeypatch.setattr(app, "jobs", {job.id: job})
    limit = 65536 if oversize else len(payload)
    monkeypatch.setattr(app, "MAX_BYTES", limit)
    keep = tmp_path / "keep.txt"
    keep.write_text("unrelated")
    observations = []
    original_init = yt_dlp.YoutubeDL.__init__

    def observe(progress):
        observations.append((progress.get("status"),
                             progress.get("downloaded_bytes"),
                             progress.get("total_bytes")))

    def init(self, options, *args, **kwargs):
        options = dict(options)
        options.update(proxy="", buffersize=4096, noresizebuffer=True)
        options["progress_hooks"] = [observe, *options.get("progress_hooks", [])]
        return original_init(self, options, *args, **kwargs)

    with ThreadingHTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            def metadata(self, url, download=False, **kwargs):
                assert url == source.url and not download
                return {
                    "id": source.video_id, "title": "Owned WAV", "duration": 8.192,
                    "url": f"http://127.0.0.1:{server.server_port}/owned.wav",
                    "ext": "wav", "protocol": "http",
                    "vcodec": "none", "acodec": "pcm_s16le",
                }

            monkeypatch.setattr(yt_dlp.YoutubeDL, "__init__", init)
            monkeypatch.setattr(yt_dlp.YoutubeDL, "extract_info", metadata)
            if oversize:
                app._guarded_worker(job.id, app._download_source_audio, source)
                assert job.status == "error" and "150 MB" in job.error
                assert not list(tmp_path.glob("audio.*"))
            else:
                path, title = app._download_source_audio(job.id, source)
                assert path.read_bytes() == payload and title == "Owned WAV"
        finally:
            server.shutdown()
            thread.join(timeout=5)

    counts = [n for status, n, total in observations
              if status == "downloading" and type(n) is int and total is None]
    assert counts, observations
    if oversize:
        assert limit < max(counts) < len(payload), observations
        assert not any(status == "finished" for status, _, _ in observations)
    else:
        assert any(status == "finished" and n == len(payload)
                   for status, n, _ in observations), observations
    assert keep.read_text() == "unrelated"
