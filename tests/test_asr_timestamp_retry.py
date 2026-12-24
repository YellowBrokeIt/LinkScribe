"""One bounded job-level recovery, with actual persistence and synthetic inference."""
from types import SimpleNamespace
import json
import zipfile
import io
import weakref

import numpy as np
import pytest
import app
import library
from sources import parse_source


@pytest.fixture
def job(monkeypatch, tmp_path):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    return app._new_job("uploaded:owned.wav")


def cue(text, start, end):
    return dict(text=text, start=start, end=end, no_speech_prob=0.1)


def prepare(monkeypatch, job, attempts, duration=4):
    events, arrays = [], []
    media = job.workdir / "input.wav"
    media.write_bytes(b"controlled decoder boundary")
    def decode(path, sampling_rate):
        assert path == str(media) and sampling_rate == 16000
        if arrays:
            assert arrays[-1]() is None, "Failed PCM retained across retry"
        pcm = np.ones(duration * sampling_rate, dtype=np.float32)
        arrays.append(weakref.ref(pcm))
        events.append("decode")
        return pcm
    def transcribe(pcm, **options):
        assert pcm is arrays[-1]()
        assert options == dict(language=None, beam_size=5, vad_filter=False,
                               no_speech_threshold=0.6, condition_on_previous_text=False,
                               word_timestamps=False)
        index = events.count("start")
        assert index < len(attempts), "Unexpected extra inference"
        if index:
            assert events[-2:] == ["closed", "decode"]
            assert "Retrying" in job.stage
        events.append("start")
        def generate():
            try:
                for item in attempts[index]:
                    if isinstance(item, Exception):
                        raise item
                    yield SimpleNamespace(**item)
            finally:
                events.append("closed")
        return generate(), SimpleNamespace(language="en")
    monkeypatch.setattr(app, "_decode_bounded_audio", decode)
    monkeypatch.setattr(app, "_whisper_model", lambda model: SimpleNamespace(transcribe=transcribe))
    monkeypatch.setattr(app, "_check_uploaded_duration", lambda path: None)
    return media, events


@pytest.mark.parametrize("kind", ["upload", "link"])
def test_job_retries_once_and_saves_only_valid_second_transcript(monkeypatch, job, kind):
    valid = [cue("Second pass", 0, 1), cue("Quiet tail", 3, 4)]
    media, events = prepare(monkeypatch, job, [[cue("Rejected prefix", 0, 1), cue("Invalid", 4, 5)], valid])
    acquisition = []
    if kind == "upload":
        app._guarded_worker(job.id, app._process_upload, media, "auto", "small")
    else:
        source = parse_source("https://vimeo.com/123456789")
        def download(identifier, requested):
            acquisition.append((identifier, requested))
            return media, "Owned fixture"
        monkeypatch.setattr(app, "_download_source_audio", download)
        app._guarded_worker(job.id, app._process_link, source, "audio", "auto", "small")
        assert acquisition == [(job.id, source)]
    assert job.status == "done" and not media.exists()
    assert events == ["decode", "start", "closed"] * 2
    saved = library.get(job.id)
    assert saved["segments"] == [{k:v for k,v in item.items() if k != "no_speech_prob"} for item in valid]
    assert saved["processing_metadata"]["asr"]["timestamp_retry"] is True
    assert job.warnings == saved["processing_metadata"]["warnings"]
    assert "retried once" in job.warnings[0]
    with zipfile.ZipFile(job.workdir / "transcript.zip") as archive:
        assert archive.read("transcript.txt") == b"Second pass\nQuiet tail\n"
        assert json.loads(archive.read("transcript.json"))["processing_metadata"] == saved["processing_metadata"]


def test_second_invalid_attempt_does_not_save_partial_record(monkeypatch, job):
    bad = [cue("Rejected prefix", 0, 1), cue("Invalid", 4, 5)]
    media, events = prepare(monkeypatch, job, [bad, bad])
    app._guarded_worker(job.id, app._process_upload, media, "auto", "small")
    assert job.status == "error" and "outside this recording" in job.error
    assert events == ["decode", "start", "closed"] * 2
    assert library.get(job.id) is None and not media.exists()
    assert not (job.workdir / "transcript.zip").exists()


@pytest.mark.parametrize("bad", [cue("Bad", -1, 1), cue("Bad", 1, 0),
    cue("Bad", float("nan"), 2), cue("Bad", 4, 4), cue("Bad", 4, float("inf")),
    cue("\ud800", 0, 1), RuntimeError("decode failed"), None])
def test_unrelated_errors_do_not_retry(monkeypatch, job, bad):
    media, events = prepare(monkeypatch, job, [[] if bad is None else [bad]])
    app._guarded_worker(job.id, app._process_upload, media, "auto", "small")
    assert job.status == "error" and library.get(job.id) is None
    assert events == ["decode", "start", "closed"]


@pytest.mark.parametrize("duration", [4, 5])
def test_retry_duration_boundary(monkeypatch, job, duration):
    monkeypatch.setattr(app, "ASR_TIMESTAMP_RETRY_MAX_SECONDS", 4)
    media, events = prepare(monkeypatch, job, [[cue("Invalid", duration, duration+1)], [cue("Valid", 0, 1)]], duration)
    app._guarded_worker(job.id, app._process_upload, media, "auto", "small")
    assert events.count("start") == (2 if duration == 4 else 1)
    assert job.status == ("done" if duration == 4 else "error")


def test_normal_success_does_not_retry_or_add_warning(monkeypatch, job):
    media, events = prepare(monkeypatch, job, [[cue("Valid", 0, 1)]])
    app._guarded_worker(job.id, app._process_upload, media, "auto", "small")
    assert job.status == "done" and not job.warnings
    assert events == ["decode", "start", "closed"]
    assert "timestamp_retry" not in library.get(job.id)["processing_metadata"]["asr"]


def test_retry_preserves_optional_timing_warning(monkeypatch, job):
    media, events = prepare(monkeypatch, job, [[cue("Invalid", 4, 5)], [cue("Valid", 0, 1)]])
    monkeypatch.setattr(app.asr_timing, "align_fixed_segments", lambda *a, **k: app.asr_timing.unavailable(a[3]))
    result = app._recognize_job_audio(job.id, media, "auto", "small", speaker_timing=True)
    assert len(result.warnings) >= 2 and "retried once" in result.warnings[0]
    assert result.asr_provenance["speaker_timing"]["status"] == "unavailable"
    assert result.segments == [{"text":"Valid", "start":0, "end":1}]
    assert events == ["decode", "start", "closed"] * 2


def test_batch_saves_recovered_item_and_continues(monkeypatch, job):
    from fastapi.testclient import TestClient
    import batch_store
    acquired, events = [], []
    first, second = "https://vimeo.com/12345671", "https://vimeo.com/12345672"
    def download(identifier, source):
        acquired.append(source.url)
        path = app.jobs[identifier].workdir / "audio.wav"
        path.write_bytes(b"controlled decoder boundary")
        return path, "Owned fixture"
    def decode(path, sampling_rate):
        assert sampling_rate == 16000
        return np.ones(64000, dtype=np.float32)
    def transcribe(pcm, **options):
        index = len(events)
        events.append(options)
        raw = [cue("Rejected prefix", 0, 1), cue("Invalid", 4, 5)] if index == 0 else [cue(f"Accepted {index}", 0, 1)]
        return iter(SimpleNamespace(**item) for item in raw), SimpleNamespace(language="en")
    monkeypatch.setattr(app, "_download_source_audio", download)
    monkeypatch.setattr(app, "_decode_bounded_audio", decode)
    monkeypatch.setattr(app, "_whisper_model", lambda _: SimpleNamespace(transcribe=transcribe))
    monkeypatch.setattr(app.pool, "submit", lambda fn, *args: fn(*args))
    client = TestClient(app.app)
    response = client.post("/api/batch", data={"urls":first+"\n"+second,"consent":"true","mode":"audio"})
    assert response.status_code == 200
    identifier = response.json()["id"]
    stored = batch_store.get(identifier)
    assert stored["status"] == "done" and acquired == [first, second] and len(events) == 3
    assert events[0] == events[1] == events[2]
    children = [library.get(item["id"]) for item in stored["jobs"]]
    assert [r["segments"][0]["text"] for r in children] == ["Accepted 1", "Accepted 2"]
    assert children[0]["processing_metadata"]["asr"]["timestamp_retry"] is True
    assert "timestamp_retry" not in children[1]["processing_metadata"]["asr"]
    with zipfile.ZipFile(io.BytesIO(client.get(f"/api/batches/{identifier}/download").content)) as archive:
        report = json.loads(archive.read("batch-report.json"))
        assert report["failed"] == 0 and "retried once" in report["items"][0]["warnings"][0]
