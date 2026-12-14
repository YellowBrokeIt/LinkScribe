"""One damaged target must not hide a different, source-aligned translation."""
import io
import json
import zipfile

import pytest
from fastapi.testclient import TestClient

import app
import batch_store
import library
from test_optional_enhancement_decode_damage import (
    ID, OTHER, BATCH, SEGMENTS, SUMMARY, WARN, seed, snapshot,
)

NOTICE = ("One saved translation could not be decoded as a valid enhancement; "
          "the other translation, original transcript and stored data are retained.")
BILINGUAL = {
    "en": [{**SEGMENTS[0], "text": "Good morning 🌍", "speaker": "Alice"}],
    "el": [{**SEGMENTS[0], "text": "Καλή σας μέρα 🌍", "speaker": "Αλίκη"}],
}


def corrupt(lang, defect):
    value = BILINGUAL[lang][0]
    return {
        "missing": [],
        "shifted": [{**value, "start": 0.125}],
        "speaker": [{**value, "speaker": 123}],
        "surrogate": [{**value, "text": "\ud800"}],
        "nan": [{**value, "extra": float("nan")}],
        "wrong-type": None,
    }[defect]


@pytest.mark.parametrize("encoding", ["UTF-8", "UTF-16le", "UTF-16be"])
@pytest.mark.parametrize("bad_lang", ["en", "el"])
@pytest.mark.parametrize("defect", ["missing", "shifted", "speaker", "surrogate", "nan", "wrong-type"])
def test_healthy_language_survives_detail_and_archive(tmp_path, monkeypatch, encoding, bad_lang, defect):
    seed(tmp_path, monkeypatch, encoding)
    healthy_lang = "el" if bad_lang == "en" else "en"
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET translations=? WHERE id=?",
                     (json.dumps({**BILINGUAL, bad_lang: corrupt(bad_lang, defect)}), ID))
    before = snapshot()
    record = library.get(ID)
    assert record["translations"] == {healthy_lang: BILINGUAL[healthy_lang]}
    assert record["segments"] == SEGMENTS and record["summary"] == SUMMARY
    assert record["processing_metadata"]["warnings"] == [WARN, NOTICE]
    assert library.get(OTHER)["processing_metadata"]["warnings"] == [WARN]
    with batch_store.archive_snapshot(BATCH) as (_, read):
        assert read(ID) == record
    assert snapshot() == before
    json.dumps(record, ensure_ascii=False, allow_nan=False).encode("utf-8")


@pytest.mark.parametrize("bad_lang", ["en", "el"])
def test_api_exports_retain_only_healthy_language(tmp_path, monkeypatch, bad_lang):
    seed(tmp_path, monkeypatch)
    healthy_lang = "el" if bad_lang == "en" else "en"
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET translations=? WHERE id=?",
                     (json.dumps({**BILINGUAL, bad_lang: corrupt(bad_lang, "shifted")}), ID))
    before = snapshot()
    with TestClient(app.app) as client:
        record = client.get(f"/api/library/{ID}").json()
        assert record["translations"] == {healthy_lang: BILINGUAL[healthy_lang]}
        txt = client.get(f"/api/library/{ID}/download/translation_txt")
        assert txt.status_code == 200 and BILINGUAL[healthy_lang][0]["text"] in txt.text
        for endpoint, prefix in [(f"/api/library/{ID}/download/zip", ""),
                                 (f"/api/batches/{BATCH}/download", f"01_{ID[:8]}/")]:
            response = client.get(endpoint)
            assert response.status_code == 200
            with zipfile.ZipFile(io.BytesIO(response.content)) as bundle:
                assert bundle.testzip() is None
                for ext in ("txt", "srt", "vtt", "json"):
                    assert prefix + f"translation_{healthy_lang}.{ext}" in bundle.namelist()
                    assert prefix + f"translation_{bad_lang}.{ext}" not in bundle.namelist()
                exported = json.loads(bundle.read(prefix + f"translation_{healthy_lang}.json"))
                assert exported == {"language": healthy_lang, "segments": BILINGUAL[healthy_lang]}
                assert NOTICE in json.loads(bundle.read(prefix + "transcript.json"))["processing_metadata"]["warnings"]
                if prefix:
                    assert NOTICE in json.loads(bundle.read("batch-report.json"))["items"][0]["warnings"]
        backup = client.get("/api/library/backup")
        assert backup.status_code == 409 and "No records were changed" in backup.json()["detail"]
    assert snapshot() == before


@pytest.mark.parametrize("raw", [
    json.dumps(BILINGUAL),
    json.dumps({"en": [], "el": []}),
    json.dumps(BILINGUAL)[:-1] + ', "en": null}',
    json.dumps({**BILINGUAL, "other": None}),
])
def test_healthy_or_ambiguous_documents_keep_existing_contract(tmp_path, monkeypatch, raw):
    seed(tmp_path, monkeypatch)
    with library._transaction() as conn:
        conn.execute("UPDATE transcripts SET translations=? WHERE id=?", (raw, ID))
    before = snapshot()
    record = library.get(ID)
    if raw == json.dumps(BILINGUAL):
        assert record["translations"] == BILINGUAL
        assert record["processing_metadata"]["warnings"] == [WARN]
    else:
        assert record["translations"] == {}
        assert len(record["processing_metadata"]["warnings"]) == 2
        assert NOTICE not in record["processing_metadata"]["warnings"]
    assert snapshot() == before
