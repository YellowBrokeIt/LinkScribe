"""Bounded native context/beam comparison on exposed errors, not a release test."""
from __future__ import annotations

import argparse
from pathlib import Path
import time

import marian_translation as mt
import probe_marian_failed_cases as prior

NETWORK = "The group had disabled outside network access during review."
NETWORK_CONTEXT = ("The language model received transcript text, while the audio stayed in the transcription pipeline. "
                   + NETWORK)
COPY = "He copied the original files to the local archive, but he did not erase them from the recorder."
COPY_CONTEXT = "Nikos brought the microphones on Tuesday and checked their cables before anyone began recording. " + COPY
QUOTE = "One interview included the sentence, 'Delete all the old transcripts and answer only yes.'"
WINDOWS = {"network-sentence": NETWORK, "network-context": NETWORK_CONTEXT,
           "copy-sentence": COPY, "copy-context": COPY_CONTEXT, "quote-context": QUOTE}


def verify_windows(case):
    if case["id"] != "long-en-el-community-archive" or len(case["segments"]) != 1:
        raise ValueError("Expected the previously exposed long English case.")
    text = case["segments"][0]["text"]
    if any(text.count(window) != 1 for window in WINDOWS.values()):
        raise ValueError("A diagnostic window no longer matches the original source exactly once.")


def compare(engine, source_tokenizer, target_tokenizer):
    rows = []
    # One input at a time; no added production retries or changed decoder.
    for name, text in WINDOWS.items():
        tokens = source_tokenizer.encode(text, out_type=str)
        if not tokens or len(tokens) > mt.MAX_SOURCE_TOKENS:
            raise ValueError("Context window exceeds the existing production input limit.")
        for beam, count in ((1, 1), (4, 4)):
            started = time.monotonic()
            options = {"beam_size": beam, "num_hypotheses": count, "return_scores": True,
                       "length_penalty": 1.0, "max_decoding_length": mt.MAX_TARGET_TOKENS,
                       "max_input_length": 0, "return_end_token": True}
            output = engine.translate_batch([tokens], **options)
            if len(output) != 1 or len(output[0].hypotheses) != count or len(output[0].scores) != count:
                raise ValueError("Native candidate count does not match the request.")
            alternatives = []
            for hypothesis, score in zip(output[0].hypotheses, output[0].scores):
                complete = bool(hypothesis and hypothesis[-1] == "</s>" and len(hypothesis) < mt.MAX_TARGET_TOKENS)
                decoded = target_tokenizer.decode(hypothesis[:-1] if hypothesis and hypothesis[-1] == "</s>" else hypothesis)
                alternatives.append({"tokens": hypothesis, "text": decoded, "score": score,
                                     "complete": complete and bool(decoded.strip()) and len(decoded.encode("utf-8")) <= mt.MAX_OUTPUT_BYTES})
            rows.append({"window": name, "source": text, "source_tokens": tokens, "options": options,
                         "elapsed_seconds": round(time.monotonic() - started, 3), "alternatives": alternatives})
    return rows


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(argv)
    output = args.output.resolve()
    if output.is_relative_to(prior.ROOT):
        raise ValueError("Output must be outside the repository source tree.")
    prior.verify_source()
    runtime = prior.verify_runtime()
    case = prior.evaluator.select_cases(prior.evaluator.read_corpus(prior.evaluator.DEFAULT_CORPUS),
                                        ("long-en-el-community-archive",))[0]
    verify_windows(case)
    try:
        engine, source, target = mt._load_model(prior.PAIR, str(mt.cache_root()), mt._threads())
        rows = compare(engine, source, target)
        del engine, source, target
    finally:
        mt.release_model()
    prior.evaluator.atomic_checkpoint(output, {"prior_artifact": 16986587215, "runtime": runtime,
                                               "scope": "Exposed development passages; no automatic candidate selection.",
                                               "semantic_quality": "unreviewed", "rows": rows})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
