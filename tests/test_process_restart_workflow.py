"""Real loopback HTTP/process lifecycle, with explicitly controlled model/provider boundaries.

No network provider, ASR, diarization or language-model quality is asserted.
The server, worker pool, SQLite journal, HTTP multipart, search and exports are real.
"""
from contextlib import contextmanager
from copy import deepcopy
import hashlib
import io
import json
from pathlib import Path
import socket
import subprocess
import sys
import time
import wave
import zipfile

import httpx
import pytest

ROOT = Path(__file__).resolve().parents[1]
FIRST = "https://www.youtube.com/watch?v=QaSuccess01"
DENIED = "https://www.youtube.com/watch?v=QaFailure01"
EN = [
    {"start": 0.0, "end": 4.0, "text": "The original proposed limit was 120 euros."},
    {"start": 4.0, "end": 8.0, "text": "Correction: the approved limit is 90 euros."},
    {"start": 8.0, "end": 12.0, "text": "Proceed only if Maria approves the purchase."},
]
EL = ["Το αρχικό όριο ήταν 120 ευρώ.", "Διόρθωση: το εγκεκριμένο όριο είναι 90 ευρώ.",
      "Προχωρήστε μόνο αν η Μαρία εγκρίνει την αγορά."]
LEGACY = "a" * 32
LEGACY_BATCH = "b" * 32
NOTE = "Subtitle text contains a NUL character. TXT and JSON retain the original text."


def serve(directory, port_file):
    # Running as a child starts a new interpreter, not just another TestClient.
    sys.path.insert(0, str(ROOT))
    import app
    import library
    import uvicorn

    directory = Path(directory)
    app.DATA_DIR = directory / "jobs"
    app.DATA_DIR.mkdir(parents=True, exist_ok=True)
    library.DB_FILE = directory / "library.sqlite3"

    def captions(identifier, language):
        if identifier != "QaSuccess01":
            raise app.ReadableError("Controlled provider denied access")
        return deepcopy(EN), "en"

    def validate_wav(path):
        # Controlled replacement for native PyAV admission: check this owned
        # fixture's real WAV header only, not the general media decoder.
        with wave.open(str(path), "rb") as media:
            assert media.getframerate() == 8000 and media.getnframes() == 96000

    def recognize(path, language, model, **kwargs):
        validate_wav(path)
        return app.RecognitionResult(deepcopy(EN), "en")

    def label(path, segments, **kwargs):
        return {"segments": [{**s, "speaker": f"Speaker {i % 2 + 1}"}
                             for i, s in enumerate(segments)],
                "warnings": [], "provenance": {"backend": "controlled-test-fixture"}}

    def translate(segments, target, **kwargs):
        assert target == "el" and len(segments) == len(EL)
        return [{**s, "text": text} for s, text in zip(segments, EL)]

    def summary(segments, **kwargs):
        return {"summary": "The corrected limit is 90 euros, subject to approval.",
                "key_points": ["Approval is required."],
                "chapters": [{"start": segments[0]["start"], "title": "Proposal"},
                             {"start": segments[1]["start"], "title": "Correction"}]}

    app._captions = captions
    app._check_uploaded_duration = validate_wav
    app._recognize = recognize
    app.assign_speakers = label
    app.translate_segments = translate
    app.summarize_segments = summary
    with socket.socket() as listener:
        listener.bind(("127.0.0.1", 0))
        listener.listen()
        Path(port_file).write_text(str(listener.getsockname()[1]), encoding="ascii")
        uvicorn.Server(uvicorn.Config(app.app, log_level="warning")).run(sockets=[listener])


@contextmanager
def server(directory, run):
    directory.mkdir(parents=True, exist_ok=True)
    port_file = directory / f"port-{run}"
    log = directory / f"server-{run}.log"
    with log.open("wb") as output:
        child = subprocess.Popen([sys.executable, str(Path(__file__).resolve()),
                                  str(directory), str(port_file)], cwd=ROOT,
                                 stdout=output, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 15
            with httpx.Client(trust_env=False, timeout=5) as client:
                while time.monotonic() < deadline:
                    assert child.poll() is None, log.read_text(errors="replace")
                    if port_file.exists():
                        try:
                            port = int(port_file.read_text())
                            client.base_url = f"http://127.0.0.1:{port}"
                            if client.get("/health").json()["service"] == "LinkScribe":
                                break
                        except (httpx.HTTPError, ValueError, KeyError):
                            pass
                    time.sleep(.05)
                else:
                    pytest.fail("Server did not start: " + log.read_text(errors="replace"))
                yield client, child.pid
        finally:
            child.terminate()
            try:
                child.wait(timeout=10)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait(timeout=5)


def get(client, path):
    response = client.get(path)
    assert response.status_code == 200, (path, response.text)
    return response


def post(client, path, **kwargs):
    response = client.post(path, **kwargs)
    assert response.status_code == 200, (path, response.text)
    return response.json()


def wait_done(client, path):
    deadline = time.monotonic() + 10
    while time.monotonic() < deadline:
        item = get(client, path).json()
        if item["status"] in {"done", "error"}:
            assert item["status"] == "done", item
            return item
        time.sleep(.05)
    pytest.fail(f"Job did not finish: {path}")


def wav_fixture():
    stream = io.BytesIO()
    with wave.open(stream, "wb") as audio:
        audio.setparams((1, 2, 8000, 96000, "NONE", "not compressed"))
        audio.writeframes(b"\0" * 192000)
    return stream.getvalue()


def members(content):
    with zipfile.ZipFile(io.BytesIO(content)) as bundle:
        assert bundle.testzip() is None
        return {name: bundle.read(name) for name in bundle.namelist()}


def test_real_http_upload_link_batch_restart_and_restore(tmp_path):
    source = tmp_path / "source"
    common = {"consent": "true", "target_language": "el", "summary": "true", "highlights": "true"}
    with server(source, 1) as (client, first_pid):
        assert "LinkScribe" in get(client, "/").text
        upload = post(client, "/api/upload", data={**common, "speakers": "true"},
                      files={"file": ("owned.wav", wav_fixture(), "audio/wav")})["id"]
        wait_done(client, f"/api/jobs/{upload}")
        link = post(client, "/api/link", data={**common, "url": FIRST, "mode": "captions"})["id"]
        wait_done(client, f"/api/jobs/{link}")
        batch = post(client, "/api/batch", data={**common, "urls": FIRST + "\n" + DENIED,
                                                   "mode": "captions"})["id"]
        batch_path = f"/api/batches/{batch}"
        status = wait_done(client, batch_path)
        assert status["completed"] == 2 and status["failed"] == 1, status
        assert status["failed_sources"] == [DENIED]
        batch_record = status["jobs"][0]["library_id"]
        ids = [upload, link, batch_record]
        paths = {i: f"/api/library/{i}" for i in ids}
        records = {i: get(client, path).json() for i, path in paths.items()}
        for i, record in records.items():
            assert [s["text"] for s in record["segments"]] == [s["text"] for s in EN]
            assert [s["text"] for s in record["translations"]["el"]] == EL
            assert record["summary"]["chapters"][1]["start"] == 4
            assert record["highlights"]["source_sha256"]
        assert records[upload]["segments"][1]["speaker"] == "Speaker 2"
        assert not list((source / "jobs").glob("**/input.*"))
        # Save both targets through the actual generation route; title-only
        # edits should not invalidate the source-derived artifacts.
        path = paths[upload]
        record = records[upload]
        record = post(client, path + "/generate/en", params={"expected_updated_at": record["updated_at"]})
        changed = client.put(path, json={"title": "Edited bilingual meeting", "segments": record["segments"],
                                         "expected_updated_at": record["updated_at"]})
        assert changed.status_code == 200, changed.text
        records[upload] = get(client, path).json()
        assert set(records[upload]["translations"]) == {"en", "el"}
        found = get(client, "/api/library?q=εγκεκριμενο+οριο").json()["items"]
        assert {item["id"] for item in found} == set(ids)
        exports = {i: members(get(client, path + "/download/zip").content) for i, path in paths.items()}
        batch_zip = members(get(client, batch_path + "/download").content)
        backup = get(client, "/api/library/backup").content
    with server(source, 2) as (client, second_pid):
        assert second_pid != first_pid
        assert get(client, batch_path).json()["failed_sources"] == [DENIED]
        assert members(get(client, batch_path + "/download").content) == batch_zip
        for i, path in paths.items():
            assert get(client, path).json() == records[i]
            assert members(get(client, path + "/download/zip").content) == exports[i]
    with server(tmp_path / "restored", 3) as (client, third_pid):
        assert third_pid not in {first_pid, second_pid}
        for expected in ({"ok": True, "total": 3, "imported": 3, "already_present": 0},
                         {"ok": True, "total": 3, "imported": 0, "already_present": 3}):
            assert post(client, "/api/library/restore", files={"file": ("backup.zip", backup)}) == expected
        for i, path in paths.items():
            assert get(client, path).json() == records[i]
            assert members(get(client, path + "/download/zip").content) == exports[i]
        assert get(client, "/api/batches").json()["items"] == []  # backups are transcripts only


def legacy_archive():
    # A supported old-format backup can contain a literal NUL in source text
    # or speaker data without a warning (older exports did not reject it).
    import library_backup
    record = {"id": LEGACY, "source": FIRST, "title": "Legacy transcript", "language": "en",
              "method": "youtube_captions", "segments": [{"start": 0.0, "end": 4.0,
              "text": "Original\x00 speech", "speaker": "Speaker 1"}], "translations": {},
              "summary": None, "created_at": 1700000000.0, "updated_at": 1700000001.0}
    payload = json.dumps({"format": library_backup.FORMAT, "version": 1, "records": [record]}).encode()
    manifest = {"format": library_backup.FORMAT, "version": 1, "records": 1,
                "sha256": hashlib.sha256(payload).hexdigest()}
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as zipped:
        zipped.writestr("manifest.json", json.dumps(manifest))
        zipped.writestr("transcripts.json", payload)
    return output.getvalue()


def test_legacy_restore_warning_survives_real_restart(tmp_path, monkeypatch):
    import batch_store
    import library
    directory = tmp_path / "legacy"
    directory.mkdir()
    monkeypatch.setattr(library, "DB_FILE", directory / "library.sqlite3")
    with server(directory, 1) as (client, first_pid):
        assert post(client, "/api/library/restore", files={"file": ("legacy.zip", legacy_archive())})["imported"] == 1
    # Seed a historical terminal journal, as would survive a prior install.
    batch_store.create(LEGACY_BATCH, [{"id": LEGACY, "source": FIRST, "title": "Legacy transcript"}], {})
    batch_store.mark_item(LEGACY, "done", library_id=LEGACY)
    batch_store.mark_batch(LEGACY_BATCH, "done")
    with server(directory, 2) as (client, second_pid):
        assert second_pid != first_pid
        path = f"/api/library/{LEGACY}"
        record = get(client, path).json()
        assert record["segments"][0]["text"] == "Original\x00 speech"
        assert client.get(path + "/download/srt").status_code == 422
        assert NOTE.encode() in members(get(client, path + "/download/zip").content)["export-notes.txt"]
        assert NOTE in " ".join(record["processing_metadata"].get("warnings", []))
        status = get(client, f"/api/batches/{LEGACY_BATCH}").json()
        assert status["with_warnings"] == 1
        assert NOTE in " ".join(status["jobs"][0]["warnings"])
        assert get(client, "/api/batches").json()["items"][0]["with_warnings"] == 1
        edited = client.put(path, json={"title": record["title"], "segments": [{"text": "Original speech"}],
                                         "expected_updated_at": record["updated_at"]})
        assert edited.status_code == 200, edited.text
        assert get(client, path + "/download/srt").status_code == 200
        assert get(client, f"/api/batches/{LEGACY_BATCH}").json()["with_warnings"] == 0


if __name__ == "__main__":
    serve(*sys.argv[1:])
