# Greek-to-English personal-name boundaries — 30 November 2026

Parent: 53ac500c1b38f941c1f08090a6657c43513ee3e6 on
feature/linkscribe-v03-reliability, draft PR #2. Version remains 0.3.0.

## Exact production output that exposed the defect

The exact-head Independent LinkScribe QA run
[46341495098](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46341495098)
used Ollama 0.40.12 and the unchanged qwen3:4b Q4_K_M model
(digest 359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7).

In the owned Greek-to-English smoke, the source began:

> Ο Νίκος έχει 2 βιβλία για το Bitcoin.

The saved translation was:

> The Nikos has 2 books for Bitcoin.

In the frozen two-person development case, the source distinguished Ελένη
from Έλενα. The actual model returned:

> Nikos sent the text to Ele, not to Elena.

and then referred to Ele as the translator. This shortens one person's name
to a prefix shared with the other person's name. The existing lexical indicator
flagged Eleni as absent, but the application still returned a completed
translation with no warning.

The same exact-head twelve-case run completed all cases but failed the language
gate: 6 automatic passes, 3 review flags and 3 errors. The duration inversion,
Bitcoin amount corruption and long Greek-to-English numeric mismatch were
rejected by existing guards. The remaining automatic passes are not semantic
approval. Long-form completeness and meaning remain unapproved.

Artifact 15343010659:
- ZIP SHA-256: db6bc642a76bc450c0f16489754ded42ef21b41d91814689b9c6058457063b1d
- translation-evaluation.json SHA-256: 3a4ba33eb764eba56dd827790fb156f2518ed4c4c53a2dab3da4e1e973fc987b
- integration.json SHA-256: 9bcd93f0adf12f1f24273894cc237895f8618014d6c47ac0e1dfe9bd6535c90a

The same run's English-to-Greek video smoke now rendered “recorded 3 short
videos” as κατέγραψε 3 σύντομα βίντεο rather than a speech-transcription verb.
This is a narrow observed prompt improvement from the corrected video-role
matcher; it does not approve the twelve-case language corpus.

## Production correction

The Greek-to-English request now adds a conditional note only when a Greek
definite article is immediately followed by a capitalized Greek name. It
explains that the article is grammatical and normally should not become an
English “the”, and asks the model to keep distinct names complete and
consistent.

The post-translation guard handles two narrow failure shapes:

1. It rejects an English “the” immediately before the conservative Latin
   transliteration of a capitalized Greek name that followed an article in the
   source.
2. When two distinct article-linked Greek names share a Latin prefix, it
   rejects that shared prefix if the output also contains one complete name.
   This catches the observed Ele / Elena collapse without rejecting complete
   Eleni / Elena or a different full English equivalent such as Helen / Elena.

A rejected result is not saved as a completed translation. The original
transcript remains available and the existing job warning path is used.
The guard does not alter source text, model output, speaker labels or timestamps.

## Scope and limitations

This is not a named-entity recognizer or general transliteration validator.
It only examines capitalized Greek words immediately following a listed
masculine/feminine definite article. It does not catch unmarked names, names
not following an article, every inflected or hyphenated form, single-name
abbreviations, every localized English equivalent, or broader identity,
role and relationship substitutions. The transliteration map is deliberately
used only for these narrow checks; it is not a display transliterator.

The prompt and validator do not solve the known long-form English/Greek
translation failures, changed amounts, temporal relations, negation, grammar,
fluency or summary fidelity. No model, decoding settings, provider policy,
frozen corpus, resource cap, or acceptance threshold changed. No v1.0 gate
is closed by this change.

## Verification

Eight focused tests cover the two observed defects, conditional guidance,
complete distinct names, an alternate full name, a common-noun negative
control, an unmarked-name limitation and source preservation. These use
synthetic responses and are structural regression checks, not model-quality
evidence.

The exact-head push workflows must pass. The independent Ollama run must be
reviewed separately; successful execution or a reduced warning count is not
semantic approval. The existing language-quality gate remains open.


## Initial implementation failure and correction

The first production commit 9b36b4a failed three focused tests in both Python
3.11 and 3.13. The exact logs from workflow 46344704683 showed that the raw
Greek article pattern and English article check had doubled backslashes in
their word/space boundaries. Consequently the matcher returned no source
names, the conditional prompt note was absent, and neither rejection guard
fired. The dependent real Ollama and real-speech jobs were skipped. These
results are a failed candidate, not verification.

The correction uses single raw-regex boundaries in both places. Six local
matcher probes now pass, including the exact “The Nikos” and “Ele / Elena”
outputs, complete Eleni / Elena, a full alternative equivalent, and a
neuter common-noun negative control. The corrected production source still
requires exact-head hosted verification and a fresh model artifact review.

## Transcript-wide segment-boundary follow-up — 30 November 2026

A focused code review found that the original shared-prefix check collected
Greek names and translated words only inside each aligned segment. ASR segment
boundaries can split the two names into different segments, so a shortened
prefix in one translated segment could escape the guard even when the complete
transcript contains the other full name.

The production check now keeps the article-to-English-"the" test local to each
aligned segment, but collects article-linked Greek name forms and translated
English words across the whole transcript for the shared-prefix comparison.
This preserves the existing conservative conditions: at least two distinct
article-linked source names must share a prefix, the output must contain that
prefix as a complete word, and at least one full source-derived form must also
appear. A single-name abbreviation remains outside this narrow guard.

A local extracted-function harness reproduced the old miss with Ελένη and
Έλενα in separate source segments and Ele / Elena in separate target
segments. The revised aggregation rejects that case, while complete Eleni
and Elena in separate segments remain accepted. Two production pytest
regressions were added for those exact cases. The full exact-head hosted suite
must still pass before this checkpoint is treated as verified.

This does not solve general name recognition, unmarked or inflected names,
alternate spellings beyond the conservative transliteration, or long-form
semantic translation. No model, prompt, provider policy, frozen corpus,
resource cap, or release threshold changed; no v1.0 gate is closed.

