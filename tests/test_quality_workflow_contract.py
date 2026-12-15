"""All actual-model cases must run with disjoint summary shards and no fail-fast."""
from pathlib import Path
import json
import re
import os
import subprocess
import sys

import pytest
import yaml


WORKFLOW = Path(__file__).parents[1] / ".github" / "workflows" / "independent-qa.yml"


def language_job():
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]["real-ollama-integration"]


def test_independent_qa_runs_full_corpora_without_shared_deadline():
    job = language_job()
    assert job["timeout-minutes"] == 35
    assert job["needs"] == "api-test-matrix"
    assert job["strategy"]["fail-fast"] is False
    assert job["strategy"]["matrix"] == {"suite": ["translation", "summary", "summary-long-el"]}
    assert job["strategy"]["max-parallel"] == 2
    assert not job.get("continue-on-error", False)
    step = next(s for s in job["steps"] if s.get("name") == "Test the actual default model on owned bilingual text")
    assert step["env"]["LINKSCRIBE_QA_SUITE"] == "${{ matrix.suite }}"
    assert step["env"]["LINKSCRIBE_OLLAMA_MODEL"] == "qwen3:4b"
    assert step["env"]["LINKSCRIBE_OLLAMA_THREADS"] == "4"
    assert step["env"]["OLLAMA_NO_CLOUD"] == "1"
    assert not step.get("continue-on-error", False)
    artifact = next(s for s in job["steps"] if s.get("uses") == "actions/upload-artifact@v4")
    assert artifact["if"] == "always()"
    assert artifact["with"]["name"] == "linkscribe-language-qa-${{ github.sha }}-${{ matrix.suite }}"
    assert "linkscr-language-qa/*.json" in artifact["with"]["path"]


@pytest.mark.skipif(sys.platform == "win32", reason="Workflow executes Bash on Ubuntu")
@pytest.mark.parametrize("suite,fail,expected,exit_code", [
    ("translation", "", ["smoke_real_ollama.py", "evaluate_translation_quality.py"], 0),
    ("translation", "smoke_real_ollama.py", ["smoke_real_ollama.py", "evaluate_translation_quality.py"], 17),
    ("translation", "evaluate_translation_quality.py", ["smoke_real_ollama.py", "evaluate_translation_quality.py"], 17),
    ("summary", "", ["evaluate_summary_quality.py"], 0),
    ("summary", "evaluate_summary_quality.py", ["evaluate_summary_quality.py"], 17),
    ("summary-long-el", "", ["measure_summary_memory.py"], 0),
    ("summary-long-el", "measure_summary_memory.py", ["measure_summary_memory.py"], 17),
    ("invalid", "", [], 2),
])
def test_actual_suite_dispatch_and_exit_propagation(tmp_path, suite, fail, expected, exit_code):
    step = next(s for s in language_job()["steps"] if s.get("name") == "Test the actual default model on owned bilingual text")
    # Execute the actual dispatch shell after model startup with a controlled
    # Python executable; no model downloads or synthetic quality claims.
    dispatch = step["run"][step["run"].index('mkdir -p "$RUNNER_TEMP/linkscr-language-qa"'):]
    mock = tmp_path / "python"
    mock.write_text('#!/bin/bash\nset -eu\nname=${1##*/}\nprintf "%s\\n" "$name" >> "$CALL_LOG"\n'
                    'if [[ "$name" == "$FAIL_SCRIPT" ]]; then exit 17; fi\n', encoding="utf-8")
    mock.chmod(0o755)
    log = tmp_path / "calls"
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}", "RUNNER_TEMP": str(tmp_path),
           "LINKSCRIBE_QA_SUITE": suite, "CALL_LOG": str(log), "FAIL_SCRIPT": fail, "ollama_pid": "42"}
    result = subprocess.run(["bash", "-eu", "-c", dispatch], env=env, capture_output=True, text=True)
    assert result.returncode == exit_code, result.stderr
    assert (log.read_text(encoding="utf-8").splitlines() if log.exists() else []) == expected
    # Fixed case selections must be passed to the actual evaluator, not merely
    # declared in a matrix label. No translation case selection is allowed.
    if suite.startswith("summary"):
        body = dispatch.split(suite + ")", 1)[1].split(";;", 1)[0]
        assert re.findall(r"--case\s+([a-z0-9-]+)", body)
    elif suite == "translation":
        assert "--case" not in dispatch.split("translation)", 1)[1].split(";;", 1)[0]


def test_summary_partitions_cover_frozen_corpus_exactly():
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]
    step = next(s for s in language_job()["steps"] if s.get("name") == "Test the actual default model on owned bilingual text")
    source = step["run"]
    partitions = [re.findall(r"--case\s+([a-z0-9-]+)", source.split(suite + ")", 1)[1].split(";;", 1)[0])
                  for suite in ("summary", "summary-long-el")]
    corpus = json.loads((WORKFLOW.parents[2] / "tests/fixtures/summary_quality_cases.json").read_text(encoding="utf-8"))
    expected = [case["id"] for case in corpus["cases"]]
    assert corpus["frozen"] is True
    assert partitions[1] == ["summary-long-el-photo-archive"]
    assert partitions[0] == [case for case in expected if case not in partitions[1]]
    assert len(set(partitions[0] + partitions[1])) == len(expected)
    check = workflow["summary-corpus-coverage"]
    assert check["needs"] == "real-ollama-integration" and check["if"] == "always()"
    assert not check.get("continue-on-error", False)
    downloads = [s for s in check["steps"] if s.get("uses") == "actions/download-artifact@v4"]
    assert [s["with"]["name"] for s in downloads] == [
        "linkscribe-language-qa-${{ github.sha }}-summary",
        "linkscribe-language-qa-${{ github.sha }}-summary-long-el"]
    assert "--commit" in check["steps"][-1]["run"]


def test_long_greek_summary_measures_existing_native_evaluator_without_extra_inference():
    job = language_job()
    install = next(s for s in job["steps"] if s.get("name") == "Install application dependencies")
    assert "psutil" in install["run"]
    step = next(s for s in job["steps"] if s.get("name") == "Test the actual default model on owned bilingual text")
    body = step["run"].split("summary-long-el)", 1)[1].split(";;", 1)[0]
    assert body.count("python tests/measure_summary_memory.py") == 1
    assert "python tests/evaluate_summary_quality.py" not in body
    assert '--ollama-pid "$ollama_pid"' in body
    assert '--summary-output "$RUNNER_TEMP/linkscr-language-qa/summary-evaluation.json"' in body
    assert '--output "$RUNNER_TEMP/linkscr-language-qa/summary-memory.json"' in body
    assert '--timeout-seconds 2100' in body  # No extension of the outer 35-minute job.
    assert '--memory-budget-mib 6144' in body
    assert '--case summary-long-el-photo-archive' in body
    artifact = next(s for s in job["steps"] if s.get("uses") == "actions/upload-artifact@v4")
    assert 'summary-memory.evaluator.log' in artifact["with"]["path"]
    assert 'linkscr-language-qa/*.json' in artifact["with"]["path"]
