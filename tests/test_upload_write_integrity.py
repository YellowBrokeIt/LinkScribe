"""Do not dispatch an upload after a storage write reports incomplete data."""
from pathlib import Path
from tempfile import SpooledTemporaryFile
from types import SimpleNamespace

import pytest
from fastapi import HTTPException


@pytest.mark.parametrize("mode,fail_at", [
    ("full", 0), ("short", 1), ("short", 2), ("zero", 1),
    ("zero", 2), ("error", 1), ("error", 2), ("close_error", 0),
])
def test_upload_write_integrity(monkeypatch, tmp_path, mode, fail_at):
    import app

    payload = b"x" * (1024 * 1024) + b"second chunk"
    incoming = SpooledTemporaryFile(max_size=1024, mode="w+b", dir=tmp_path)
    incoming.write(payload)
    file = SimpleNamespace(filename="owned.wav", file=incoming)
    job = SimpleNamespace(id="owned-job", workdir=tmp_path / "job")
    job.workdir.mkdir()
    target = job.workdir / "input.wav"
    monkeypatch.setattr(app, "jobs", {job.id: job})
    monkeypatch.setattr(app, "_new_job", lambda **kwargs: job)
    monkeypatch.setattr(app, "_check_browser_origin", lambda request: None)
    monkeypatch.setattr(app, "_submission_key", lambda request: None)
    calls = []
    def dispatch(*args, **kwargs):
        calls.append((args, kwargs))
        return {"id": job.id}
    monkeypatch.setattr(app, "_start_receipted_job", dispatch)
    original_open = Path.open

    class FaultyWriter:
        def __init__(self, stream):
            self.stream = stream
            self.writes = 0

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            self.stream.close()
            if mode == "close_error":
                raise OSError("injected close failure")

        def write(self, data):
            self.writes += 1
            if self.writes == fail_at:
                if mode == "short":
                    return self.stream.write(data[:-1])
                if mode == "zero":
                    return 0
                if mode == "error":
                    raise OSError("injected storage failure")
            return self.stream.write(data)

    def open_target(path, *args, **kwargs):
        stream = original_open(path, *args, **kwargs)
        return FaultyWriter(stream) if path == target and args == ("wb",) else stream
    monkeypatch.setattr(Path, "open", open_target)

    def submit():
        return app.submit_upload(SimpleNamespace(), file, language="auto", model="small",
                                 consent=True, speakers=False, target_language="none",
                                 summary=False, highlights=False)

    if mode == "full":
        assert submit() == {"id": job.id}
        assert target.read_bytes() == payload
        assert len(calls) == 1 and calls[0][0][2] == target
        assert calls[0][1] == {"key": None, "kind": "upload"}
    else:
        with pytest.raises(HTTPException) as error:
            submit()
        assert error.value.status_code == 503
        assert error.value.detail == "Processing storage is unavailable."
        assert not calls and job.id not in app.jobs and not job.workdir.exists()
    assert incoming.closed
