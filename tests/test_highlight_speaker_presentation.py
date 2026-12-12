"""Saved speaker labels are annotation, not generated or inferred speech."""
from copy import deepcopy
import io
import json
import re
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import library
import library_backup


SEGMENTS = [
    {"start": 0., "end": 2., "text": "The first claim.\nA literal ``` fence.",
     "speaker": 'Ομιλητής `A` <img src=x onerror="bad()">\nline'},
    {"start": 2., "end": 4., "text": "  Unlabelled words.  "},
    {"start": 4., "end": 6., "text": "Δεν εγκρίθηκε. <script>bad()</script>", "speaker": "Ομιλητής Β"},
]


def spoken_blocks(markdown):
    return [match.group(2) for match in re.finditer(r"(?m)^(`{3,})text\n(.*?)\n\1$", markdown, re.S)]


def record(segments):
    return {"source": "owned", "title": "Speaker fixture", "language": "el", "method": "saved",
            "segments": segments, "highlights": app.select_highlights(segments, "el")}


def test_exact_attributed_speech_and_literal_labels():
    original = record(deepcopy(SEGMENTS))
    before = deepcopy(original)
    files = app._exports(original, include_zip=False)
    md = files["highlights.md"].decode()
    assert spoken_blocks(md) == [s["text"] for s in SEGMENTS]
    assert [int(n) for n in re.findall(r"(?m)^### Source segment (\d+)$", md)] == [1, 2, 3]
    assert 'Speaker label: `` ' + json.dumps(SEGMENTS[0]["speaker"], ensure_ascii=False) + ' ``' in md
    assert "No speaker label." in md
    assert 'Speaker label: ` "Ομιλητής Β" `' in md
    assert "A label is not a verified identity" in md
    assert json.loads(files["highlights.json"]) == original["highlights"]
    assert original == before


@pytest.mark.parametrize("labels", [False, True])
def test_unlabelled_excerpts_keep_verbatim_group(labels):
    segments = [{**{k: v for k, v in s.items() if k != "speaker"}, **({"speaker": " "} if labels else {})}
                for s in SEGMENTS]
    r = record(segments)
    md = app._exports(r, requested="highlights.md")["highlights.md"].decode()
    assert spoken_blocks(md) == [r["highlights"]["excerpts"][0]["text"]]
    assert "### Source segment" not in md and "Speaker label:" not in md


def test_stale_speaker_binding_is_not_exported():
    r = record(deepcopy(SEGMENTS))
    r["segments"][0]["speaker"] = "Changed after selection"
    assert app._exports(r, requested="highlights.md") == {}
    assert app._exports(r, requested="highlights.json") == {}


def test_real_library_job_zip_backup_and_recreated_labels(monkeypatch, tmp_path):
    monkeypatch.setattr(library, "DB_FILE", tmp_path / "library.sqlite3")
    monkeypatch.setattr(app, "DATA_DIR", tmp_path / "jobs")
    app.jobs.clear()
    app.batches.clear()
    try:
        job = app._new_job("owned", "Speaker fixture")
        segments = deepcopy(SEGMENTS)
        app._write_exports(job.id, segments, "el", "saved", highlights=app.select_highlights(segments, "el"))
        stored = library.get(job.id)
        client = TestClient(app.app)
        for prefix in (f"/api/jobs/{job.id}", f"/api/library/{job.id}"):
            md = client.get(prefix + "/download/highlights_md")
            assert md.status_code == 200 and spoken_blocks(md.text) == [s["text"] for s in segments]
            assert "Ομιλητής Β" in md.text
            with zipfile.ZipFile(io.BytesIO(client.get(prefix + "/download/zip").content)) as z:
                assert z.read("highlights.md") == md.content
                assert json.loads(z.read("highlights.json")) == stored["highlights"]
        backup, count = library_backup.make_backup()
        assert count == 1
        app.jobs.clear()
        assert library.delete(job.id)
        assert library_backup.restore_backup(backup)["imported"] == 1
        assert library.get(job.id) == stored
        assert client.get(f"/api/library/{job.id}/download/highlights_md").content == md.content
        segments[0]["speaker"] = "New speaker"
        library.update(job.id, stored["title"], segments)
        assert client.get(f"/api/library/{job.id}/download/highlights_md").status_code == 404
        regenerated = client.post(f"/api/library/{job.id}/highlights")
        assert regenerated.status_code == 200
        after = client.get(f"/api/library/{job.id}/download/highlights_md").text
        assert 'Speaker label: ` "New speaker" `' in after and "onerror" not in after
        assert spoken_blocks(after) == [s["text"] for s in segments]
    finally:
        app.jobs.clear()
        app.batches.clear()
