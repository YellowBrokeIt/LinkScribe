"""Keep selection exactly stable while allocating context only for winning passages."""
import hashlib
import json
from pathlib import Path

import source_highlights as highlights


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(",", ":")).encode("utf-8")).hexdigest()


def synthetic(count=6000):
    def word(n):
        return "term" + "".join(chr(97 + n // (26 ** i) % 26) for i in range(4))
    return [{"start": i, "end": i + 0.8,
             "text": " ".join(word(i * 12 + j) for j in range(12)) + "."}
            for i in range(count)]


def fallback_case():
    source = synthetic(240)
    source[30]["text"] = "The approved amount is 90 euros, not 900."
    source[31]["text"] = "Only if Μαρία agrees in writing."
    source[100]["text"] = "Unrelated context " * 900 + "."
    source[101]["text"] = "Separate passage " * 900 + "."
    source[102]["text"] = "The revised deadline is Friday."
    return source


def test_exact_frozen_corpus_outputs():
    fixtures = Path(__file__).with_name("fixtures")
    for name, expected in EXPECTED_CORPORA.items():
        cases = json.loads((fixtures / name).read_text(encoding="utf-8"))["cases"]
        outputs = [highlights.select_highlights(case["segments"], case["source_language"]) for case in cases]
        for case, output in zip(cases, outputs):
            highlights.validate_highlights(output, case["segments"])
        assert digest(outputs) == expected


def test_exact_context_fallback_output():
    source = fallback_case()
    result = highlights.select_highlights(source)
    highlights.validate_highlights(result, source)
    assert digest(result) == EXPECTED_FALLBACK


# Exact outputs captured from the unchanged parent selector before optimization.
EXPECTED_CORPORA = {'source_highlights_development.json': 'fbd56412d88091d4052217799c611e4515ebce851c59853a7babf4cbb741be01', 'source_highlights_validation_v1.json': 'faed6cfe0cbd3a67816050551231f82b02063e0c6ab9988580a24b1959b6414c'}
EXPECTED_FALLBACK = 'a9625a5b996b3721ad10d42aff02e6b1e629661f1b85755ec24f96b9c9068da0'
