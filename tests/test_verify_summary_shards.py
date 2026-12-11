"""Synthetic report admission controls; no native inference is claimed."""
from copy import deepcopy
import json
import pytest
import verify_summary_shards as verifier

COMMIT = "a" * 40


def reports():
    root = verifier.ROOT
    raw = (root / verifier.CORPUS).read_bytes()
    corpus = json.loads(raw)
    hashes = {name: verifier.sha((root / name).read_bytes()) for name in verifier.SOURCE_FILES}
    hashes[str(root / verifier.CORPUS)] = verifier.sha(raw)
    identity = {"sha256": hashes, "git_commit": COMMIT, "git_status": ""}
    runtime = {"url": "http://127.0.0.1:11434", "configured_model": "qwen3:4b",
               "model": {"digest": "test-digest", "modified_at": "first"},
               "version": {"version": "0.40.12"}, "inference_options": {"num_thread": 4}}
    base = {"schema_version": 1, "complete": True, "corpus_complete": False,
            "semantic_quality": "unreviewed", "corpus_sha256": verifier.sha(raw),
            "corpus_version": corpus["corpus_version"], "corpus_case_count": len(corpus["cases"]),
            "source_before": identity, "source_after": identity, "runtime_before": runtime,
            "runtime_after": runtime, "summary_input_limits_bytes": {"request": 6000}, "failed_case_count": 0}
    output = []
    for is_long in (False, True):
        selected = [c for c in corpus["cases"] if (c["id"] == verifier.LONG_EL) == is_long]
        data = deepcopy(base)
        data.update(run_id=str(is_long), requested_count=len(selected), completed_count=len(selected),
                    selected_case_ids=[c["id"] for c in selected], cases=[{
                        "id": c["id"], "fixture": c, "complete": True, "semantic_quality": "unreviewed",
                        "structural_pass": True, "checks": {key: True for key in verifier.REQUIRED_CHECKS},
                        "requests": [{"kind": "inference", "response_evidence_available": True}]}
                        for c in selected])
        output.append(data)
    return output


def test_disjoint_complete_reports_allow_separate_model_install_timestamps():
    short, long_el = reports()
    long_el["runtime_before"]["model"]["modified_at"] = "second"
    assert len(verifier.verify(short, long_el, COMMIT)) == 6


@pytest.mark.parametrize("corruption", [
    "cancelled", "duplicate", "missing_case", "wrong_commit", "dirty_source", "changed_source",
    "different_model", "different_limits", "different_options", "different_runtime", "failed_case",
    "missing_check", "false_check", "no_inference_evidence", "wrong_fixture", "same_run", "wrong_corpus",
])
def test_reject_incomplete_or_incompatible_reports(corruption):
    short, long_el = reports()
    if corruption == "cancelled":
        long_el["complete"] = False
    elif corruption == "duplicate":
        long_el["selected_case_ids"] = short["selected_case_ids"]
    elif corruption == "missing_case":
        short["cases"].pop()
    elif corruption == "wrong_commit":
        long_el["source_before"]["git_commit"] = "b" * 40
    elif corruption == "dirty_source":
        long_el["source_before"]["git_status"] = " M app.py"
    elif corruption == "changed_source":
        long_el["source_before"]["sha256"]["app.py"] = "bad"
    elif corruption == "different_model":
        long_el["runtime_before"]["model"]["digest"] = "different"
    elif corruption == "different_limits":
        long_el["summary_input_limits_bytes"]["request"] = 123
    elif corruption == "different_options":
        long_el["runtime_before"]["inference_options"]["num_thread"] = 2
    elif corruption == "different_runtime":
        long_el["runtime_before"]["version"]["version"] = "other"
    elif corruption == "failed_case":
        long_el["failed_case_count"] = 1
    elif corruption == "missing_check":
        long_el["cases"][0]["checks"].pop("fresh_interpreter_matches")
    elif corruption == "false_check":
        long_el["cases"][0]["checks"]["fresh_interpreter_matches"] = False
    elif corruption == "no_inference_evidence":
        long_el["cases"][0]["requests"][0]["response_evidence_available"] = False
    elif corruption == "wrong_fixture":
        long_el["cases"][0]["fixture"]["source_language"] = "en"
    elif corruption == "same_run":
        long_el["run_id"] = short["run_id"]
    elif corruption == "wrong_corpus":
        long_el["corpus_sha256"] = "different"
    with pytest.raises(ValueError):
        verifier.verify(short, long_el, COMMIT)
