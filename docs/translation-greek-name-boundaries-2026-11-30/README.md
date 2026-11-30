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



## Full-name collision discovered in actual Qwen output — 30 November 2026

A later retained translation artifact exposed a different failure from the already guarded Ele / Elena prefix shortening. In the exact-head independent run [46362631001](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46362631001), artifact [15352777531](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46362631001/artifacts/15352777531), the frozen dev-el-en-people-and-roles case had two distinct source names and roles:

- Ο Νίκος έστειλε το κείμενο στην Ελένη, όχι στην Έλενα.
- Η Ελένη είναι η μεταφράστρια. Ο Νίκος κάνει την ηχογράφηση και η Έλενα ελέγχει τους υπότιτλους.

Ollama 0.40.12 with the unchanged qwen3:4b model returned:

- Nick sent the text to Elena, not to Elena.
- Elena is the translator. Nick does the audio recording and Elena checks the subtitles.

The actual translation-evaluation.json has SHA-256 b73c8ee55da402ec527ea0e38a725daca7423fa751a3718d0e600edab9905105. The case was automatically flagged for review and its semantic quality remained unreviewed; it is direct evidence of a name-identity/role collapse, not an accepted translation.

### Production guard added

The transcript-wide guard now checks a second, distinct failure shape: when two distinct article-linked Greek names share a conservative Latin prefix, the output contains only one of their known full target forms. This catches Ελένη/Έλενα both becoming Elena. The existing shared-prefix-shortening check runs first, preserving its original diagnostic for Ele / Elena. The reviewed full English equivalent Helen remains allowed for Ελένη when the other person is rendered as Elena. The alternative list is intentionally tiny and evidence-backed; this is not general name recognition or transliteration.

Two direct regressions replay the exact retained source/output and the same collapse across separate source/target segments. An application/API regression feeds the actual bad translation through the link pipeline and verifies that the job remains usable with a visible warning, no completed translation in SQLite or exports, and the original Greek transcript intact after clearing in-memory job state. Existing complete Eleni/Elena and Helen/Elena tests remain.

Local verification on the exact candidate source plus the published 7dc284b test corrections: 243 translation boundary/model/name/numeric/duration/video tests and 82 summary/feature/robustness tests passed, with 33 additional summary evaluator/prompt/placeholder/memory tests passed. The full repository suite is reserved for hosted verification because the local container lacks yt_dlp.

The guard was published in `bb4bee3`. Exact-head structural verification completed: Ubuntu 1,139 tests + 54 subtests; Windows and macOS 1,133 + 54 each (six Linux-only process controls skipped); independent Python 3.11/3.13 each 1,139 + 54; browser QA 36/36; real audio upload and candidate archive installation passed. The independent Qwen 3 4B language/summary evaluation was still running at the last PR update and its retained output must be reviewed. Structural checks do not prove semantic translation quality. It can only reject this narrow observed collision; it does not prove that the names, roles or the rest of a translation are semantically correct. No English/Greek quality or v1.0 gate is closed.


## Cross-segment name swap and pronoun handling — candidate follow-up

A focused replay against the published `bb4bee3` guard found two opposite
behaviors. When the two names were swapped between aligned segments
(`Ελένη → Elena`, `Έλενα → Eleni`), the transcript-wide presence check
accepted the result because both complete names appeared somewhere. Conversely,
when the first name was legitimately replaced by a pronoun
(`Ελένη → She`, `Έλενα → Elena`), the same presence check rejected it because
one full name was absent.

The candidate keeps the existing article-to-`the` and shared-prefix checks,
but evaluates distinct-name mappings against each aligned source/result
segment. If a segment contains only one of two known peer names, it rejects
the other person's full form in that segment when the source person's own
known form is absent. If the segment contains both names, it still rejects a
one-form collapse. A segment that uses a pronoun or otherwise omits a name is
not rejected solely for absence.

A local source-derived helper harness reproduced both behaviors in the
published implementation. The candidate harness then checked seven cases:
same-segment collapse, cross-segment collapse, swapped names, pronoun
replacement, complete Eleni/Elena, the reviewed Helen/Elena alternative, and
shared-prefix shortening; all seven matched their expected outcomes. Two
repository regressions were added for the swap and pronoun cases.

This is a narrow identity-consistency guard, not general named-entity
recognition or semantic translation approval. The candidate is on
`feature/linkscribe-name-role-swap-guard`, branched from `bb4bee3`.
Cross-platform and browser workflows are required before it is integrated into
PR #2. The independent real-model run for `bb4bee3` is not cancelled or
replaced; its retained output remains useful because this change does not alter
the model prompt or decoding. The English/Greek quality and v1.0 gates remain
open.


## Source-regex inspection correction — 30 November 2026

Before hosted verification, exact-source inspection caught an implementation
mistake in the first swap-guard candidate: the article-to-English-`the`
regular expression had been written with doubled raw-string backslashes.
That would have disabled the existing `The Nikos` rejection. It was corrected
in commit `76e756e` to use actual regex word/space boundaries. The existing
`test_english_article_before_greek_personal_name_is_rejected` regression is
the direct acceptance check for this path.

The local helper replay was rerun after the correction: the `The Nikos`
case rejects, the neuter common-noun control accepts, and the seven swap,
collapse, pronoun, complete-name, alias and shared-prefix cases retain their
expected outcomes. This remains local targeted evidence only; the candidate's
cross-platform/browser workflows are still required.


### Regression diagnostic alignment

The existing cross-segment collision test previously expected the old
transcript-wide `collapsed distinct Greek personal names` message. The
segment-aware implementation now reports the more precise
`changed the identity of a distinct Greek personal name` diagnostic for a
single-name segment translated as its peer. The test was renamed and its
expected diagnostic updated; the same-segment collapse test still expects the
original collapse diagnostic. No production acceptance condition was removed.
