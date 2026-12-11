#!/usr/bin/env python3
"""Verify actual summary coverage across two independently timed QA jobs.

This never synthesizes a full-corpus evaluator artifact or approves meaning.
Both original reports remain the primary evidence.
"""
import argparse
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CORPUS = "tests/fixtures/summary_quality_cases.json"
SOURCE_FILES = ("app.py", "enhancements.py", "library.py", "library_backup.py",
                "batch_store.py", "tests/evaluate_summary_quality.py")
LONG_EL = "summary-long-el-photo-archive"
REQUIRED_CHECKS = frozenset((
    "source_segments_preserved", "all_source_characters_reached_source_requests",
    "summary_nonempty", "key_points_nonempty", "chapters_use_source_starts",
    "chapter_order", "chapters_match_actual_chunk_starts", "valid_summary_phase_sequence",
    "synthesis_inputs_preserved", "indexed_greek_projection_preserved",
    "english_source_excerpt_projection_preserved", "transcript_txt_preserved",
    "transcript_json_preserved", "summary_json_preserved", "zip_contains_identical_exports",
    "summary_markdown_preserved", "srt_source_text_preserved", "vtt_source_text_preserved",
    "input_unmodified", "chunker_received_original_source", "inference_inputs_byte_bounded",
    "job_done_without_warnings", "configured_model_used", "database_reload_matches",
    "fresh_interpreter_matches",
))


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def source_hashes(identity, root):
    hashes = identity["sha256"]
    require(isinstance(hashes, dict) and len(hashes) == len(SOURCE_FILES) + 1,
            "Unexpected source hash inventory")
    corpus_keys = [key for key in hashes if key.replace("\\", "/").endswith("/" + CORPUS)]
    require(len(corpus_keys) == 1, "Missing or ambiguous corpus hash")
    expected = {name: sha((root / name).read_bytes()) for name in SOURCE_FILES}
    expected[corpus_keys[0]] = sha((root / CORPUS).read_bytes())
    require(hashes == expected, "Source or corpus hash differs from checkout")


def verify(short, long_el, commit, *, root=ROOT):
    corpus_raw = (root / CORPUS).read_bytes()
    corpus = json.loads(corpus_raw)
    fixtures = {case["id"]: case for case in corpus["cases"]}
    require(corpus["frozen"] is True and LONG_EL in fixtures and len(fixtures) == len(corpus["cases"]),
            "Unexpected summary corpus")
    expected_partitions = ([key for key in fixtures if key != LONG_EL], [LONG_EL])
    runtime_signatures = []
    limits = []
    for report, expected in zip((short, long_el), expected_partitions):
        require(report["complete"] is True and report["corpus_complete"] is False
                and report["semantic_quality"] == "unreviewed" and not report.get("error"),
                "Incomplete, failed or unexpected evaluator report")
        require(report["schema_version"] == 1 and report["corpus_sha256"] == sha(corpus_raw)
                and report["corpus_version"] == corpus["corpus_version"]
                and report["corpus_case_count"] == len(fixtures), "Corpus identity differs")
        require(report["selected_case_ids"] == expected
                and report["requested_count"] == report["completed_count"] == len(expected)
                and [item["id"] for item in report["cases"]] == expected,
                "Missing, extra, duplicate or reordered summary cases")
        before, after = report["source_before"], report["source_after"]
        require(before == after and before["git_commit"] == commit and before["git_status"] == "",
                "Source revision or working tree differs")
        source_hashes(before, root)
        runtime = report["runtime_before"]
        require(runtime == report["runtime_after"] and runtime["model"]["digest"],
                "Model runtime changed or is unidentified")
        runtime_signatures.append((runtime["url"], runtime["configured_model"], runtime["model"]["digest"],
                                   runtime["version"], runtime["inference_options"]))
        limits.append(report["summary_input_limits_bytes"])
        require(report["failed_case_count"] == 0, "One or more actual summary cases failed")
        for item in report["cases"]:
            require(item["fixture"] == fixtures[item["id"]] and item["complete"] is True
                    and item["semantic_quality"] == "unreviewed" and item["structural_pass"] is True
                    and not item.get("error") and REQUIRED_CHECKS <= item["checks"].keys()
                    and all(value is True for value in item["checks"].values())
                    and any(event["kind"] == "inference" and event["response_evidence_available"] is True
                            for event in item["requests"]), "Invalid or unsuccessful case: " + item["id"])
    require(short["run_id"] != long_el["run_id"], "Duplicate run identity")
    require(runtime_signatures[0] == runtime_signatures[1] and limits[0] == limits[1],
            "Shards used different model identity, runtime, options or limits")
    return list(fixtures)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--commit", required=True)
    parser.add_argument("--short", type=Path, required=True)
    parser.add_argument("--long-el", type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        raw = [path.read_bytes() for path in (args.short, args.long_el)]
        cases = verify(*(json.loads(value) for value in raw), args.commit)
    except (OSError, KeyError, TypeError, ValueError) as exc:
        print("Summary corpus verification failed: " + str(exc))
        return 1
    print(json.dumps({"complete_structural_coverage": True, "semantic_quality": "unreviewed",
                      "commit": args.commit, "case_ids": cases,
                      "source_report_sha256": [sha(value) for value in raw]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
