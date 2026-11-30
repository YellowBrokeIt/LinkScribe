"""Keep the frozen English/Greek summary corpus in the real-model QA path."""
from pathlib import Path


def test_independent_qa_runs_full_summary_corpus_after_translation():
    workflow = Path(__file__).parents[1] / ".github" / "workflows" / "independent-qa.yml"
    content = workflow.read_text(encoding="utf-8")
    job = content.split("  real-ollama-integration:\\n", 1)[1]

    translation_index = job.index("tests/evaluate_translation_quality.py")
    summary_index = job.index("tests/evaluate_summary_quality.py")
    assert translation_index < summary_index

    command_end = job.index('          exit "$qa_status"', summary_index)
    summary_command = job[summary_index:command_end]
    assert "summary-evaluation.json" in summary_command
    assert "--case" not in summary_command

    artifact_step = job.split("- name: Preserve exact language-evaluation evidence", 1)[1]
    assert "linkscr-language-qa/*.json" in artifact_step
