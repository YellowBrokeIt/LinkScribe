"""Isolated paired native ASR experiment; never changes the application default."""
from __future__ import annotations

import argparse
import hashlib
import importlib
import importlib.metadata
import json
import os
from pathlib import Path
import re
import tempfile
import time
from unittest.mock import patch

SEED = 1729
ARMS = ("baseline", "zero_temperature")
VERSIONS = {"faster-whisper": "1.2.1", "ctranslate2": "4.9.4", "av": "16.1.0"}
APP_BLOB = "6a82c1c04b519971026a744675bc75e9bf7a4230"


def run_arm(app, engine, audio, path, language, arm, seed, describe, checkpoint, *, word_timestamps=False):
    """Use production admission, with only the temperature option varied."""
    if arm not in ARMS:
        raise ValueError("Unknown experiment arm")
    result = {"arm": arm, "status": "running", "requests": [], "raw_segments": []}
    checkpoint(result)
    started = time.monotonic()
    iterators = []

    class ObservedEngine:
        def transcribe(self, actual, **kwargs):
            if actual is not audio or result["requests"]:
                raise AssertionError("Expected one inference on the identical PCM")
            options = dict(kwargs)
            if word_timestamps:
                options["word_timestamps"] = True
            if arm == "zero_temperature":
                options["temperature"] = 0.0
            result["requests"].append(options)
            checkpoint(result)
            segments, info = engine.transcribe(actual, **options)
            result["info"] = describe(info)
            checkpoint(result)

            def observed():
                try:
                    for segment in segments:
                        result["raw_segments"].append(describe(segment))
                        checkpoint(result)
                        yield segment
                finally:
                    close = getattr(segments, "close", None)
                    if close:
                        close()

            iterator = observed()
            iterators.append(iterator)
            return iterator, info

    try:
        seed(SEED)
        with patch.object(app, "_decode_bounded_audio", return_value=audio), \
                patch.object(app, "_whisper_model", return_value=ObservedEngine()):
            recognized = app._recognize(path, language, "small")
        result.update(status="accepted", segments=recognized.segments, language=recognized.language)
    except app.ReadableError as exc:
        result.update(status="rejected", error=str(exc))
    except Exception as exc:
        result.update(status="error", error=f"{type(exc).__name__}: {exc}")
    finally:
        for iterator in iterators:
            iterator.close()
        result["elapsed_seconds"] = round(time.monotonic() - started, 3)
        checkpoint(result)
    return result


def evaluate(result, case, frozen):
    if case in ("silence", "white_noise"):
        return {"no_speech": result["status"] == "rejected" and
                result.get("error") == "No spoken words were detected in this recording." and
                len(result["requests"]) == (0 if case == "silence" else 1)}
    checks = {"accepted": result["status"] == "accepted" and len(result["requests"]) == 1}
    if case == "film":
        raw = result["raw_segments"]
        checks["raw_bounds"] = bool(raw) and all(frozen.timed(x) and x["start"] < frozen.DURATION for x in raw)
        for name, lo, hi, pattern in frozen.ANCHORS:
            text = " ".join(x["text"] for x in raw if frozen.timed(x) and lo <= x["start"] <= x["end"] <= hi)
            checks[name] = bool(re.search(pattern, frozen.normalize(text)))
    return checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    args.output.mkdir(parents=True, exist_ok=False)
    report = {"complete": False, "semantic_quality": "unreviewed", "seed": SEED, "cases": {}, "model_events": []}
    target = args.output / "comparison.json"

    def save():
        temporary = target.with_suffix(".tmp")
        temporary.write_text(json.dumps(report, ensure_ascii=True, indent=2, allow_nan=False) + "\n")
        temporary.replace(target)

    save()
    try:
        data = (root / "app.py").read_bytes()
        if hashlib.sha1(f"blob {len(data)}\0".encode() + data).hexdigest() != APP_BLOB:
            raise ValueError("Unexpected production app source")
        report["versions"] = {key: importlib.metadata.version(key) for key in VERSIONS}
        if report["versions"] != VERSIONS:
            raise ValueError("Native runtime differs from the failed run")
        os.environ["LINKSCRIBE_DEVICE"] = "cpu"
        import resource
        import app
        import library
        import numpy as np
        import ctranslate2
        import smoke_real_links as observer
        import check_asr_dailymotion_tail_followup as frozen
        from smoke_real_asr_quality import word_edits
        if Path(app.__file__).resolve() != root / "app.py":
            raise ValueError("Wrong app imported")
        report["source_hashes"] = observer.source_hashes()
        report["license"] = observer.FIXTURES[frozen.FIXTURE]
        observer.observe_model_resolution(importlib.import_module("faster_whisper.transcribe"),
            lambda kind, **fields: (report["model_events"].append({"kind": kind, **fields}), save()), lambda: "comparison")
        with tempfile.TemporaryDirectory(prefix="linkscr-temperature-") as temp:
            directory = Path(temp)
            app.DATA_DIR = directory / "jobs"
            library.DB_FILE = directory / "library.sqlite3"
            engine = app._whisper_model("small")
            if not any(event.get("identity_complete") and event.get("resolved_revision") == frozen.MODEL_REVISION and
                       event.get("files", {}).get("model.bin", {}).get("sha256") == frozen.MODEL_SHA256
                       for event in report["model_events"]):
                raise ValueError("Model identity differs from the failed run")

            def compare(case, media, audio, language="auto", reference=None):
                identity = observer.array_evidence(audio)
                entry = report["cases"][case] = {"pcm": identity, "arms": {}}
                for arm in ARMS:
                    def checkpoint(item):
                        entry["arms"][arm] = item
                        save()
                    result = run_arm(app, engine, audio, media, language, arm,
                                     ctranslate2.set_random_seed, observer.evidence_value, checkpoint)
                    if observer.array_evidence(audio) != identity:
                        raise ValueError("Native inference mutated the input PCM")
                    result["checks"] = evaluate(result, case, frozen)
                    if case != "silence":
                        effective = result.get("info", {}).get("transcription_options", {})
                        result["checks"]["effective_temperature"] = effective.get("temperatures") == (
                            [0.0] if arm == ARMS[1] else [0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
                        if arm == ARMS[1]:
                            previous = entry["arms"][ARMS[0]]
                            baseline_options = previous.get("info", {}).get("transcription_options", {})
                            result["checks"]["only_temperature_changed"] = (
                                len(result["requests"]) == len(previous["requests"]) == 1 and
                                {k: v for k, v in result["requests"][0].items() if k != "temperature"} == previous["requests"][0] and
                                bool(baseline_options) and bool(effective) and
                                {k: v for k, v in effective.items() if k != "temperatures"} ==
                                {k: v for k, v in baseline_options.items() if k != "temperatures"})
                    if reference is not None:
                        hypothesis = " ".join(x["text"] for x in result.get("segments", []))
                        result["word_metrics"] = word_edits(reference, hypothesis)
                        result["checks"]["language"] = result.get("language") == language
                        if arm == ARMS[1]:
                            result["checks"]["no_additional_word_errors"] = (
                                result["word_metrics"]["word_errors"] <= entry["arms"][ARMS[0]]["word_metrics"]["word_errors"])
                    result["process_peak_rss_kib_so_far"] = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
                    save()

            # Controls execute even if the public provider is unavailable.
            for case in ("silence", "white_noise"):
                media = directory / (case + ".wav")
                media.write_bytes(observer.generated_nonspeech(case)[0])
                compare(case, media, app._decode_bounded_audio(str(media), sampling_rate=16000))
            fixture_path = root / "docs/asr-vimeo-followup-2026-11-28/quiet-fixtures.json"
            fixtures = json.loads(fixture_path.read_text())["cases"]
            report["quiet_fixture_manifest_sha256"] = observer.digest(fixture_path)
            for fixture in fixtures:
                if fixture["provenance"]["transform"] != "none":
                    continue
                media = root / "docs/large-v3-hosted-results-2026-11-28/artifact/inputs" / fixture["audio_file"]
                if observer.digest(media) != fixture["audio_sha256"]:
                    raise ValueError("Development audio source hash differs")
                audio = app._decode_bounded_audio(str(media), sampling_rate=16000)
                compare(fixture["id"], media, audio, fixture["language"], fixture["reference"])
                compare(fixture["id"] + "-derived-quiet", media, audio * np.float32(0.1),
                        fixture["language"], fixture["reference"])
            source = app.parse_source(frozen.URL)
            job = app._new_job(source.url)
            media, _ = app._download_source_audio(job.id, source)
            audio = app._decode_bounded_audio(str(media), sampling_rate=16000)
            report["film_identity"] = {"media_sha256": observer.digest(media), "pcm": observer.array_evidence(audio)}
            save()
            if (report["film_identity"]["media_sha256"] != frozen.AUDIO_SHA256 or
                    report["film_identity"]["pcm"]["pcm_sha256"] != frozen.PCM_SHA256 or len(audio) != 11746325):
                raise ValueError("Acquisition or decoded PCM differs from the failed fixture")
            compare("film", media, audio)
        report["source_unchanged"] = observer.source_hashes() == report["source_hashes"]
        report["complete"] = True
        report["candidate_screen_passed"] = (report["source_unchanged"] and len(report["cases"]) == 7 and
            all(all(case["arms"][ARMS[1]]["checks"].values()) for case in report["cases"].values()))
    except Exception as exc:
        report["error"] = f"{type(exc).__name__}: {exc}"
    finally:
        save()
    return 0 if report.get("candidate_screen_passed") else 1


if __name__ == "__main__":
    raise SystemExit(main())
