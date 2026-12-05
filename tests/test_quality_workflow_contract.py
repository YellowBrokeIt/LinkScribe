"""Both complete actual-model corpora must run independently without fail-fast."""
from pathlib import Path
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
    assert job["strategy"]["matrix"] == {"suite": ["translation", "summary"]}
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
           "LINKSCRIBE_QA_SUITE": suite, "CALL_LOG": str(log), "FAIL_SCRIPT": fail}
    result = subprocess.run(["bash", "-eu", "-c", dispatch], env=env, capture_output=True, text=True)
    assert result.returncode == exit_code, result.stderr
    assert (log.read_text(encoding="utf-8").splitlines() if log.exists() else []) == expected
    assert "--case" not in dispatch
