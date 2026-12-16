"""No native execution here; exact source and bounded probe contracts."""
from types import SimpleNamespace

import pytest
import probe_marian_context_alternatives as p


class Tokens:
    def encode(self, text, out_type=str):
        return text.split()

    def decode(self, tokens):
        return " ".join(tokens)


def test_original_windows_match_once():
    case = p.prior.evaluator.select_cases(p.prior.evaluator.read_corpus(p.prior.evaluator.DEFAULT_CORPUS),
                                          ("long-en-el-community-archive",))[0]
    p.verify_windows(case)
    with pytest.raises(ValueError):
        p.verify_windows({**case, "segments": [{"text": p.NETWORK}]})


def test_bounded_alternatives_preserve_every_native_hypothesis():
    def infer(tokens, **options):
        assert len(tokens) == 1 and len(tokens[0]) <= p.mt.MAX_SOURCE_TOKENS
        assert options["max_input_length"] == 0 and options["return_end_token"] is True
        n = options["num_hypotheses"]
        return [SimpleNamespace(hypotheses=[[str(i), "</s>"] for i in range(n)], scores=[-i for i in range(n)])]
    rows = p.compare(SimpleNamespace(translate_batch=infer), Tokens(), Tokens())
    assert len(rows) == 2 * len(p.WINDOWS)
    for row in rows:
        assert row["source"] == p.WINDOWS[row["window"]]
        assert len(row["alternatives"]) == row["options"]["num_hypotheses"]
        assert all(alt["complete"] for alt in row["alternatives"])


def test_incomplete_candidates_are_retained_without_claiming_completion():
    def infer(tokens, **options):
        n = options["num_hypotheses"]
        return [SimpleNamespace(hypotheses=[["clipped"]] * n, scores=[0] * n)]
    rows = p.compare(SimpleNamespace(translate_batch=infer), Tokens(), Tokens())
    assert all(not alt["complete"] for row in rows for alt in row["alternatives"])


def test_input_overflow_never_calls_native(monkeypatch):
    monkeypatch.setattr(p.mt, "MAX_SOURCE_TOKENS", 1)
    with pytest.raises(ValueError, match="input limit"):
        p.compare(SimpleNamespace(translate_batch=lambda *a, **k: pytest.fail("unexpected inference")), Tokens(), Tokens())


def test_invalid_native_candidate_count_is_not_silently_accepted():
    with pytest.raises(ValueError, match="candidate count"):
        p.compare(SimpleNamespace(translate_batch=lambda *a, **k: []), Tokens(), Tokens())
