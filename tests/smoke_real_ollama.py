"""Real optional Ollama integration, using an already installed local model.

Run explicitly, not in the network-free pytest suite:
    PYTHONPATH=. .venv/bin/python tests/smoke_real_ollama.py

This exercises owned English/Greek text -> actual local inference -> SQLite ->
translated subtitle and summary exports. It does not claim to test audio ASR.
No models are downloaded, no service is started, and no credentials are used by
this script. LINKSCRIBE_OLLAMA_MODEL selects the summary model; the optional
LINKSCRIBE_TRANSLATION_MODEL override selects the translation model independently.
"""
from __future__ import annotations

import io
import json
import re
import sys
import tempfile
import time
import copy
from contextlib import contextmanager
from pathlib import Path
import zipfile

from fastapi.testclient import TestClient

import app
import diagnostics
import enhancements
import library


EXAMPLES = [
    ("en", "el", [
        {"start": 0.5, "end": 4.0, "text": "Maria recorded 3 short videos in Athens.", "speaker": "Speaker 1"},
        {"start": 4.0, "end": 8.5, "text": "The videos explain how to save and translate a transcript.", "speaker": "Speaker 1"},
    ]),
    ("el", "en", [
        {"start": 1.0, "end": 4.5, "text": "Ο Νίκος έχει 2 βιβλία για το Bitcoin.", "speaker": "Speaker 2"},
        {"start": 4.5, "end": 9.0, "text": "Σήμερα διαβάζει στο σπίτι και κρατά σημειώσεις στα ελληνικά.", "speaker": "Speaker 2"},
    ]),
]


def model_identities():
    """Identify both installed task models before exercising actual inference."""
    tags = enhancements.local_ollama_json("/api/tags")
    identities = {}
    for task in ("summary", "translation"):
        _url, model = enhancements.ollama_settings(task=task)
        names = {model}
        if ":" not in model.rsplit("/", 1)[-1]:
            names.add(model + ":latest")
        selected = next((item for item in tags.get("models", []) if isinstance(item, dict)
                         and (item.get("name") in names or item.get("model") in names)), None)
        assert selected and selected.get("digest"), f"No installed identity for {task} model {model}"
        identities[task] = {"configured_model": model, "model": copy.deepcopy(selected),
                            "profile": enhancements.translation_profile() if task == "translation" else "json"}
    return identities


@contextmanager
def observe_task_models(identities):
    """Verify which configured model each actual application task calls."""
    original_transport = enhancements.local_ollama_json
    original_translate, original_summary = app.translate_segments, app.summarize_segments
    requests = []
    active_task = None

    def task_wrapper(task, function):
        def wrapped(*args, **kwargs):
            nonlocal active_task
            previous = active_task
            active_task = task
            try:
                return function(*args, **kwargs)
            finally:
                active_task = previous
        return wrapped

    def observed(path, payload=None, timeout=1.5):
        request_record = None
        if path == "/api/chat":
            assert active_task in identities, "Model call outside a recorded application task"
            assert payload["model"] == identities[active_task]["configured_model"], (
                active_task, payload["model"], identities[active_task]["configured_model"])
            request_record = {
                "kind": "control" if enhancements.is_ollama_control_request(payload) else "inference",
                "task": active_task,
                "model": payload["model"],
                "options": copy.deepcopy(payload.get("options", {})),
                "format": copy.deepcopy(payload.get("format")),
                "think": payload.get("think"),
                "messages": copy.deepcopy(payload.get("messages", [])),
            }
            requests.append(request_record)
        try:
            response = original_transport(path, payload, timeout=timeout)
        except Exception as exc:
            if request_record is not None:
                request_record["transport_error"] = f"{type(exc).__name__}: {exc}"
            raise
        if request_record is not None:
            message = response.get("message") if isinstance(response, dict) else None
            request_record["response"] = {
                "done": response.get("done") if isinstance(response, dict) else None,
                "done_reason": response.get("done_reason") if isinstance(response, dict) else None,
                "content": message.get("content") if isinstance(message, dict) else None,
                "total_duration": response.get("total_duration") if isinstance(response, dict) else None,
                "prompt_eval_count": response.get("prompt_eval_count") if isinstance(response, dict) else None,
                "eval_count": response.get("eval_count") if isinstance(response, dict) else None,
            }
        return response

    enhancements.local_ollama_json = observed
    app.translate_segments = task_wrapper("translation", original_translate)
    app.summarize_segments = task_wrapper("summary", original_summary)
    try:
        yield requests
    finally:
        enhancements.local_ollama_json = original_transport
        app.translate_segments, app.summarize_segments = original_translate, original_summary


def main() -> None:
    readiness = diagnostics.report()["ollama"]
    assert readiness["available"] and readiness["model_available"] and readiness["translation_model_available"], readiness
    identities = model_identities()
    version = enhancements.local_ollama_json("/api/version").get("version", "unknown")
    previous_jobs, previous_db = app.DATA_DIR, library.DB_FILE
    results = []
    failures = []
    created_jobs = []
    try:
        with tempfile.TemporaryDirectory(prefix="linkscr-qa-ollama-") as folder:
            root = Path(folder)
            app.DATA_DIR = root / "jobs"
            library.DB_FILE = root / "library.sqlite3"
            with TestClient(app.app) as client, observe_task_models(identities) as requests:
                for language, target, segments in EXAMPLES:
                    print(f"Testing real Ollama {version}, translation={readiness['translation_model_configured']}, "
                          f"summary={readiness['model_configured']}: "
                          f"{language} -> {target}, summary and exports", file=sys.stderr, flush=True)
                    started = time.monotonic()
                    request_start = len(requests)
                    result = {"source_language": language, "target_language": target}
                    try:
                        job = app._new_job(f"owned-test-text:{language}", title="Owned bilingual integration text")
                        created_jobs.append(job.id)
                        app._enhance_and_save(job.id, segments, language, "owned_test_text", None,
                                              False, target, True)
                        result["job_status"] = job.status
                        result["warnings"] = list(job.warnings)
                        if job.status != "done":
                            raise AssertionError(f"Job did not complete: {vars(job)}")

                        response = client.get(f"/api/library/{job.id}")
                        if response.status_code != 200:
                            raise AssertionError(f"Library lookup failed: {response.status_code} {response.text}")
                        record = response.json()
                        result["source_preserved"] = record.get("segments") == segments
                        if not result["source_preserved"]:
                            raise AssertionError("The original transcript was not preserved exactly.")

                        translations = record.get("translations")
                        translated = translations.get(target) if isinstance(translations, dict) else None
                        if not isinstance(translated, list) or len(translated) != len(segments):
                            raise AssertionError("A complete translated segment list was not saved.")
                        for original, translated_segment in zip(segments, translated):
                            assert translated_segment["text"].strip()
                            assert translated_segment["text"] != original["text"]
                            for key in ("start", "end", "speaker"):
                                assert translated_segment[key] == original[key]
                        result["translation"] = [segment["text"] for segment in translated]
                        combined = " ".join(segment["text"] for segment in translated)
                        if target == "el":
                            assert re.search("[Α-ω]", combined), combined
                            assert "3" in combined or "τρία" in combined.lower(), combined
                        else:
                            assert "Bitcoin" in combined, combined
                            assert "2" in combined or "two" in combined.lower(), combined

                        translation_exports = {}
                        for export in ("translation_txt", "translation_srt", "translation_vtt", "translation_json"):
                            exported = client.get(f"/api/library/{job.id}/download/{export}")
                            translation_exports[export] = {
                                "status_code": exported.status_code,
                                "bytes": len(exported.content),
                            }
                            assert exported.status_code == 200 and exported.content, export
                        result["translation_exports"] = translation_exports

                        summary = record.get("summary")
                        result["summary"] = summary
                        summary_warnings = [warning for warning in job.warnings
                                            if warning.startswith("Summary:")]
                        if isinstance(summary, dict):
                            result["summary_status"] = "available"
                            assert summary.get("summary", "").strip() and summary.get("key_points")
                            assert summary.get("chapters")
                            assert all(chapter["start"] in {item["start"] for item in segments}
                                       for chapter in summary["chapters"])
                            summary_exports = {}
                            for export in ("summary_md", "summary_json"):
                                exported = client.get(f"/api/library/{job.id}/download/{export}")
                                summary_exports[export] = {
                                    "status_code": exported.status_code,
                                    "bytes": len(exported.content),
                                }
                                assert exported.status_code == 200 and exported.content, export
                            result["summary_exports"] = summary_exports
                        else:
                            result["summary_status"] = "rejected" if summary_warnings else "missing"
                            result["summary_warning"] = summary_warnings
                            summary_exports = {}
                            for export in ("summary_md", "summary_json"):
                                exported = client.get(f"/api/library/{job.id}/download/{export}")
                                summary_exports[export] = {"status_code": exported.status_code,
                                                           "bytes": len(exported.content)}
                                assert exported.status_code == 404, export
                            result["summary_exports"] = summary_exports
                            failures.append({
                                "source_language": language,
                                "stage": "summary",
                                "status": result["summary_status"],
                                "warnings": summary_warnings,
                            })

                        if isinstance(summary, dict) and summary_warnings:
                            failures.append({"source_language": language,
                                             "stage": "summary_warning",
                                             "warnings": summary_warnings})
                        other_warnings = [warning for warning in job.warnings
                                          if not warning.startswith("Summary:")]
                        if other_warnings:
                            failures.append({"source_language": language,
                                             "stage": "optional_enhancement_warnings",
                                             "warnings": other_warnings})

                        archive_response = client.get(f"/api/library/{job.id}/download/zip")
                        assert archive_response.status_code == 200 and archive_response.content, "zip"
                        with zipfile.ZipFile(io.BytesIO(archive_response.content)) as archive:
                            members = archive.namelist()
                            assert f"translation_{target}.srt" in members
                            assert ("summary.md" in members) == isinstance(summary, dict)
                        result["zip"] = {"status_code": archive_response.status_code,
                                         "bytes": len(archive_response.content),
                                         "members": members}

                        actual_requests = requests[request_start:]
                        task_names = {item["task"] for item in actual_requests}
                        assert task_names == {"translation", "summary"}, task_names
                        result["inference_requests"] = [item for item in actual_requests if item["kind"] == "inference"]
                        result["control_requests"] = [item for item in actual_requests if item["kind"] == "control"]
                        if any(item.get("transport_error") for item in actual_requests):
                            raise AssertionError("An Ollama request failed; see retained request records.")
                    except Exception as exc:
                        result["error"] = f"{type(exc).__name__}: {exc}"
                        failures.append({"source_language": language,
                                         "stage": "integration",
                                         "error": result["error"]})
                    finally:
                        result["elapsed_seconds"] = round(time.monotonic() - started, 2)
                        result["requests"] = requests[request_start:]
                    results.append(result)
    finally:
        app.DATA_DIR, library.DB_FILE = previous_jobs, previous_db
        for job_id in created_jobs:
            app.jobs.pop(job_id, None)

    report = {
        "result": "FAIL" if failures else "PASS",
        "ollama_version": version,
        "models": identities,
        "semantic_quality": "unreviewed",
        "examples": results,
        "failures": failures,
        "interpretation": (
            "This is an execution and persistence integration, not semantic approval. "
            "Any rejected or missing summary remains a failure; the report continues "
            "through both language directions to preserve all actual outputs."
        ),
    }
    print(json.dumps(report, ensure_ascii=True, indent=2))
    if failures:
        raise SystemExit(1)

if __name__ == "__main__":
    main()
