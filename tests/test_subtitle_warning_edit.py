"""A corrected saved transcript must not advertise obsolete subtitle failures."""
import io
import zipfile

from fastapi.testclient import TestClient

import app
import library


def test_corrected_subtitle_warning_through_edit_backup_restore(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "source.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    source = [{"start": 0, "end": 2, "text": "Hello\x00 κόσμε", "speaker": "Αλίκη"}]
    translation = [{**source[0], "text": "Greek\x00 translation"}]
    historic = "Recognition quality requires review."
    job = app._new_job("uploaded:clip.wav", "Bilingual clip")
    app._write_exports(job.id, source, "en", "saved", translations={"el": translation},
                       processing_metadata={"warnings": [historic]})
    client = TestClient(app.app)
    path = f"/api/library/{job.id}"
    saved = client.get(path).json()
    assert len(saved["processing_metadata"]["warnings"]) == 3
    assert client.get(path + "/download/srt").status_code == 422
    edit = {"title": "Renamed clip", "segments": source,
            "expected_updated_at": saved["updated_at"]}
    assert client.put(path, json=edit).status_code == 200
    saved = client.get(path).json()
    assert len(saved["processing_metadata"]["warnings"]) == 3
    edit.update(segments=[{**source[0], "text": "Hello κόσμε"}],
                expected_updated_at=saved["updated_at"])
    assert client.put(path, json=edit).status_code == 200
    saved = client.get(path).json()
    assert saved["translations"] == {}
    assert saved["processing_metadata"]["warnings"] == [historic]
    assert client.get(f"/api/jobs/{job.id}").json()["warnings"] == [historic]
    for fmt in ("srt", "vtt"):
        response = client.get(path + f"/download/{fmt}")
        assert response.status_code == 200
        assert "Hello κόσμε" in response.text
    with zipfile.ZipFile(io.BytesIO(client.get(path + "/download/zip").content)) as archive:
        assert "export-notes.txt" not in archive.namelist()
    backup = client.get("/api/library/backup")
    assert backup.status_code == 200
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "restored.sqlite3")
    app.jobs.clear()
    result = client.post("/api/library/restore", files={"file": ("backup.zip", backup.content)})
    assert result.status_code == 200, result.text
    assert result.json()["imported"] == 1
    assert client.get(path).json() == saved


def test_source_warning_retained_while_speaker_contains_nul(tmp_path, monkeypatch):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "source.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    monkeypatch.setattr(app, "jobs", {})
    monkeypatch.setattr(app, "batches", {})
    source = [{"start": 0, "end": 2, "text": "Hello", "speaker": "A\x00B"}]
    translation = [{**source[0], "text": "Γεια"}]
    historic = "Earlier optional output was unavailable."
    job = app._new_job("uploaded:clip.wav", "Clip")
    app._write_exports(job.id, source, "en", "saved", translations={"el": translation},
                       processing_metadata={"warnings": [historic]})
    client = TestClient(app.app)
    path = f"/api/library/{job.id}"
    saved = client.get(path).json()
    assert len(saved["processing_metadata"]["warnings"]) == 3
    edit = {"title": saved["title"], "segments": [{**source[0], "text": "Corrected"}],
            "expected_updated_at": saved["updated_at"]}
    assert client.put(path, json=edit).status_code == 200
    saved = client.get(path).json()
    assert saved["processing_metadata"]["warnings"] == [
        historic, f"transcript.srt / transcript.vtt unavailable: {library.SUBTITLE_NUL_MESSAGE}"]
    assert client.get(path + "/download/vtt").status_code == 422
    edit.update(segments=[{**edit["segments"][0], "speaker": "AB"}],
                expected_updated_at=saved["updated_at"])
    assert client.put(path, json=edit).status_code == 200
    assert client.get(path).json()["processing_metadata"]["warnings"] == [historic]
    assert client.get(path + "/download/vtt").status_code == 200
