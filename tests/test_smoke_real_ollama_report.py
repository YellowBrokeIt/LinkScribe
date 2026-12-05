"""The optional real-Ollama smoke report remains useful when summaries fail."""
from __future__ import annotations

import copy
import importlib.util
import io
import json
from pathlib import Path
from types import SimpleNamespace
import zipfile

import pytest

import enhancements


SPEC = importlib.util.spec_from_file_location(
    "linkscr_smoke_report_target", Path(__file__).with_name("smoke_real_ollama.py")
)
smoke = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(smoke)


class FakeResponse:
    def __init__(self, status_code: int, content: bytes = b"", data=None):
        self.status_code = status_code
        self.content = content
        self.text = content.decode("utf-8", errors="replace")
        self._data = data

    def json(self):
        return copy.deepcopy(self._data)


def test_smoke_continues_both_directions_and_fails_closed_on_summary_rejection(monkeypatch, capsys):
    identities = {
        "summary": {"configured_model": "unit-summary", "model": {"digest": "a" * 64}, "profile": "json"},
        "translation": {"configured_model": "unit-translation", "model": {"digest": "b" * 64}, "profile": "json"},
    }
    readiness = {
        "available": True,
        "model_available": True,
        "translation_model_available": True,
        "translation_model_configured": "unit-translation",
        "model_configured": "unit-summary",
    }
    monkeypatch.setattr(smoke.diagnostics, "report", lambda: {"ollama": readiness})
    monkeypatch.setattr(smoke, "model_identities", lambda: copy.deepcopy(identities))

    def transport(path, payload=None, timeout=1.5):
        if path == "/api/version":
            return {"version": "0.40.12"}
        assert path == "/api/chat"
        content = (
            "A concise factual summary of the transcript content in English, at most 8 key points"
            if payload["model"] == "unit-summary" else
            '{"translations":["synthetic translation"]}'
        )
        return {
            "done": True,
            "done_reason": "stop",
            "message": {"role": "assistant", "content": content},
            "total_duration": 123,
            "prompt_eval_count": 12,
            "eval_count": 18,
        }

    monkeypatch.setattr(smoke.enhancements, "local_ollama_json", transport)

    jobs = {}
    records = {}
    targets = {}
    next_id = 0

    def new_job(source, title):
        nonlocal next_id
        next_id += 1
        job = SimpleNamespace(id=f"owned-{next_id}", status="queued", warnings=[])
        jobs[job.id] = job
        return job

    def translate(segments, target, source_language=None):
        smoke.enhancements.local_ollama_json(
            "/api/chat",
            {"model": identities["translation"]["configured_model"],
             "messages": [{"role": "system", "content": "Translate owned test text."},
                          {"role": "user", "content": "Owned source fixture."}]},
            timeout=240,
        )
        translated_text = (
            "Η Μαρία κατέγραψε 3 σύντομα βίντεο στην Αθήνα."
            if target == "el" else
            "Nikos has 2 books about Bitcoin."
        )
        return [{**segment, "text": translated_text} for segment in segments]

    def summarize(segments, source_language=None):
        smoke.enhancements.local_ollama_json(
            "/api/chat",
            {"model": identities["summary"]["configured_model"],
             "messages": [{"role": "system", "content": "Summarize owned test text."},
                          {"role": "user", "content": "Owned source fixture."}]},
            timeout=240,
        )
        raise enhancements.EnhancementError(
            "Ollama returned an instruction placeholder instead of a factual summary."
        )

    def enhance(job_id, segments, language, method, audio, speakers, target, summary_enabled):
        translated = smoke.app.translate_segments(segments, target, source_language=language)
        try:
            summary = smoke.app.summarize_segments(segments, source_language=language)
        except enhancements.EnhancementError as exc:
            jobs[job_id].warnings.append(f"Summary: {exc}")
            summary = None
        jobs[job_id].status = "done"
        records[job_id] = {
            "segments": copy.deepcopy(segments),
            "translations": {target: translated},
            "summary": summary,
        }
        targets[job_id] = target

    class FakeClient:
        def __init__(self, _application):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *_exc):
            return False

        def get(self, path):
            parts = path.strip("/").split("/")
            assert parts[:2] == ["api", "library"]
            job_id = parts[2]
            if len(parts) == 3:
                return FakeResponse(200, data=records[job_id])
            export = parts[-1]
            if export in {"summary_md", "summary_json"}:
                return FakeResponse(404)
            if export == "zip":
                output = io.BytesIO()
                with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                    archive.writestr(f"translation_{targets[job_id]}.srt", "fixture")
                return FakeResponse(200, output.getvalue())
            if export in {"translation_txt", "translation_srt", "translation_vtt", "translation_json"}:
                return FakeResponse(200, b"fixture export")
            raise AssertionError(f"Unexpected export route: {path}")

    monkeypatch.setattr(smoke, "TestClient", FakeClient)
    monkeypatch.setattr(smoke.app, "_new_job", new_job)
    monkeypatch.setattr(smoke.app, "_enhance_and_save", enhance)
    monkeypatch.setattr(smoke.app, "translate_segments", translate)
    monkeypatch.setattr(smoke.app, "summarize_segments", summarize)
    monkeypatch.setattr(smoke.app, "jobs", jobs)

    with pytest.raises(SystemExit) as stopped:
        smoke.main()
    assert stopped.value.code == 1

    report = json.loads(capsys.readouterr().out)
    assert report["result"] == "FAIL"
    assert report["semantic_quality"] == "unreviewed"
    assert [item["source_language"] for item in report["examples"]] == ["en", "el"]
    assert [item["target_language"] for item in report["examples"]] == ["el", "en"]
    assert len(report["failures"]) == 2
    for example in report["examples"]:
        assert example["summary_status"] == "rejected"
        assert example["source_preserved"] is True
        assert example["translation_exports"]
        assert all(item["status_code"] == 200 for item in example["translation_exports"].values())
        assert all(item["status_code"] == 404 for item in example["summary_exports"].values())
        assert f"translation_{example['target_language']}.srt" in example["zip"]["members"]
        assert "summary.md" not in example["zip"]["members"]
        summary_request = next(item for item in example["requests"] if item["task"] == "summary")
        assert "Summarize owned test text." in summary_request["messages"][0]["content"]
        assert "A concise factual summary" in summary_request["response"]["content"]
        assert summary_request["response"]["done_reason"] == "stop"
        assert "error" not in example
