# Working toward a usable v1.0

The project goal is a working local transcript application. A version number is
not a substitute for verified workflows. The user authorized continued building,
investigation and fixes on 26 November 2026, including assistant-run testing.
Testing on the user's Linux machines is not required for this work.

Development continues on `feature/linkscribe-v03-reliability` and draft PR #2.
The stable branch remains unchanged while the release gates below are open.
The application version remains **0.3.0**.


## Sentence-aware translation fragmentation — 30 November 2026

The exact-head Qwen 3 4B artifact at parent `fd8831a` exposed that long transcript segments were cut at arbitrary whitespace, including inside sentences and quotations. The actual request log split `A separate donation ` from its continuation and `She had lent it to the ` from `βιβλιοθήκη...`. The model consequently returned incomplete clauses and changed a pronoun. Reassembly also collapsed original paragraph breaks with a space join.

The candidate now prefers paragraph, sentence and clause boundaries within the unchanged serialized-byte budget, falling back to words/characters only when necessary. Both JSON and dedicated plain-text paths preserve original leading/trailing whitespace and reassemble with exact concatenation. Deterministic local checks cover 26 cases; repository tests cover sentence, paragraph, quote and separator preservation.

The exact parent language run [46347132400](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46347132400) completed 12 cases but failed with 4 automatic passes, 4 review flags and 4 errors. The new fragmenter requires exact-head hosted tests and a fresh real-model artifact review. This is a pipeline correctness fix, not a translation-quality approval. Model, provider rules, source corpora, output schema, resource limits and acceptance thresholds are unchanged. No v1.0 gate is closed.

[Fragmentation evidence](translation-sentence-fragmentation-2026-11-30/README.md).

### Sentence-fragmentation regression follow-up — 30 November 2026

The first exact-head candidate run at `3eaa0a2` exposed one stale test expectation, not a production failure: `tests/test_translation_models.py` still asserted that concatenating model-input cores reproduced the source without restoring whitespace. The corrected test now verifies the exact non-whitespace cores sent to the model and separately verifies that the application reassembles them with every original separator. A local targeted run passed 141 tests. The hosted matrix at `3eaa0a2` is therefore not green: Linux/Windows/macOS and Python 3.11/3.13 failed on that single obsolete assertion; browser, fresh Linux installation and source-archive installation passed. Real upload/Ollama jobs were skipped after the unit/API failure. A new exact-head run is required after the test correction.

## Video-recording / transcription regression — 30 November 2026

The exact-head run on `1b368d1` ([workflow 46339141992](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46339141992))
completed all twelve Qwen 3 4B translation cases but failed the language gate:
**6 automatic passes, 3 review flags and 3 errors**. The elapsed-duration,
Bitcoin amount and long Greek-to-English numeric cases were correctly rejected.
An automatic pass is not semantic approval: the long English-to-Greek archive
output mistranslated multiple ordinary words and relations, and the short
English-to-Greek smoke output translated "recorded 3 short videos" as
`απομαγνητοφώνησε 3 σύντομα βίντεο`, confusing video capture with speech
transcription. The Greek-to-English name case also shortened distinct `Ελένη`
to `Ele`. The complete translation artifact is workflow artifact
`15341502195` (ZIP SHA-256
`242611e0051ec6f978bb2e9da8e1e67e6695ff78f9fd64554ebe379314eac4db`).
Its extracted evaluation SHA-256 is
`e4f7630c47819cda71b976784746d5502110ffff4a0199110bee855527e748e4`.

The same run's bilingual smoke completed both directions, saved both summaries,
and verified translation/summary exports and ZIP members. Its report says
`result: PASS`, but explicitly records `semantic_quality: unreviewed`; this
small owned-text smoke is not a language-quality pass. The extracted integration
report SHA-256 is
`06432aa7ce9bdc2595d44cd52e034e36cf8a0e301f8957dd348cdf9f1d7a9d37`.
The actual smoke output is retained and independently inspected.

The new candidate adds conditional bilingual video-recording terminology and
a narrow bidirectional guard. When the source explicitly describes recording
or filming a video, the model is told not to translate that action as speech
transcription. If the returned segment nevertheless substitutes a transcription
verb, LinkScribe rejects that translation and preserves the original transcript.
A source that explicitly describes both video recording and speech transcription
is not rejected. Six focused tests cover the observed error, both directions,
conditional guidance, a negative context, and legitimate explicit transcription.

This guard is not a general grammar/name/meaning validator. It does not repair
the `Ele` name error or the long-form translation defects. Exact-head hosted
structural tests, installation/browser/upload checks and a new real-model
evaluation are required. No model, decoding setting, provider policy, transcript,
schema, resource cap, validation corpus or release threshold changed. No v1.0
gate is closed by this candidate.


## Summary prompt and diagnostic follow-up — 30 November 2026

The exact-head default-model run [46328930052](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46328930052)
completed all twelve Qwen 3 4B translation cases but failed the independent
language gate: **6 automatic passes, 3 review flags and 3 errors**. The duration
case was now rejected by the new elapsed-duration guard; the Bitcoin amount
`5,000 sats` was correctly rejected after the model emitted `5,00.000 sats`;
the long Greek-to-English case was rejected for changed numeric values. Automatic
passes are still not semantic approval: retained output includes wrong names,
objects and approval wording, and the long Greek translation is incomplete.

The same run's actual smoke integration failed when the summary placeholder
guard correctly rejected a generic instruction echo. The application preserved
the transcript and saved warning, but the smoke script asserted that a completed
job had no warnings and stopped before checking the saved translation, exports
or the Greek direction. Its `integration.json` artifact was empty. The exact
artifact is retained as workflow artifact `15337762724` (ZIP SHA-256
`7f72248bc3a58c68f7eb6192809ef5d006fa1b9731949b75c2169be5835177d8`).

The current candidate adds generic anti-placeholder and distinct-proposition
instructions to every summary stage, rejects normalized duplicate key points
instead of silently deduplicating them, and upgrades the real Ollama smoke
observer to retain each actual request message and parsed response content.
The smoke integration now continues through both English and Greek cases,
checks transcript/translation persistence and exports even when an optional
summary is rejected, and records the summary's 404 exports explicitly. It
still exits nonzero for any missing/rejected summary or warning; this is
diagnostic completeness, not a relaxed acceptance gate.

Focused request-contract and duplicate-point tests were added. Exact-head
hosted tests and a new actual default-model evaluation remain required.
The captured summary response is unreviewed until its artifact is inspected
against the original source and criteria. No model, provider access rule,
resource cap, output schema, validation corpus or release threshold changed.
No v1.0 gate is closed by this candidate.

The exact-head structural workflow for commit `e71f0dd` completed successfully
as [run 46338085517](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46338085517):
Ubuntu passed 1,105 tests and 54 subtests; Windows and macOS each passed 1,099
tests and 54 subtests, skipping only six Linux-specific process controls. These
results verify the production prompt/duplicate-point tests and ordinary unit/API
suite at that commit. They do not execute the real Ollama smoke or approve
generated meaning. The smoke script's new report path receives an explicit
syntax test in the follow-up candidate; its actual two-language model run is
still required.


The follow-up exact-head candidate `5bc6edd` also passed
[hosted workflow 46338511085](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46338511085):
Ubuntu passed 1,106 tests and 54 subtests; Windows and macOS each passed 1,100
tests and 54 subtests, skipping only six Linux-specific process controls. The
new smoke-script AST test passed in all three environments. This verifies the
diagnostic harness syntax and structural suite, not a live Ollama run. The
summary prompt's effect on actual Qwen output remains unverified.




## Translation matcher follow-up — 30 November 2026

The `9a42d76` logs showed that the first regex correction fixed the opening
word boundary but left both closing boundaries double-escaped. The same
request-builder regression failed on Python 3.11 and 3.13. The source now uses
single real boundaries at both ends. The prior candidate remains superseded;
the new exact-head tests and actual model run are pending.

## Translation prompt implementation correction — 30 November 2026

The first prompt-candidate commit `f427ab1` had a double-escaped Python word
boundary in the English terminology matcher. A local regex probe reproduced
the non-match. That candidate is superseded; its workflow results are not
counted. The corrected source uses the real word-boundary pattern, and its
exact-head request-builder tests plus actual Ollama evaluation remain required.

## Latest translation prompt candidate — 30 November 2026

At parent `71b4345`, the retained Ollama artifact exposed an audio-domain
terminology failure: “transcript” and “transcription” were rendered as
`μετάλλευση` in the first English-to-Greek case. The new candidate adds a
context-sensitive bilingual distinction only when transcript terminology and
recording/speech context both occur in the source. It does not change model,
decoding, request-size limits, output schema, numeric/script guards or
acceptance criteria.

Five deterministic request-builder tests cover both directions and negative
context controls. They use synthetic replies and do not establish translation
quality. Exact-new-head model evaluation is pending; the 12-case corpus and
all original review criteria remain unchanged. See
[translation context evidence](translation-context-glossary-2026-11-30/README.md).
No release gate is closed by this prompt change.

## Duration-role translation follow-up — 30 November 2026

The exact-head run [46323141939](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46323141939)
completed the 12-case \`qwen3:4b\` evaluation with 7 automatic passes, 3 review
flags and 2 errors. Review of the retained artifact found an automatic-pass
semantic inversion: \`Transcription took 12 minutes\` became
\`Η απομαγνητοφώνηση ξεκίνησε σε 12 λεπτά\`. The numeric guard preserved the
number but cannot infer its role. The same run's smoke integration failed
closed when the known summary instruction echo was rejected. The exact artifact,
hashes and remaining failures are recorded in
[duration-role evidence](translation-duration-role-2026-11-30/README.md).

The new candidate adds conditional elapsed-duration guidance and a narrow
bidirectional guard against converting an explicit elapsed duration into a
future start delay. Six focused tests cover both language directions, correct
duration wording, an independent future start time, and a source that contains
both relations. These structural checks do not approve model meaning. Exact-head
hosted tests and a new actual default-model evaluation remain required. No model,
provider policy, numeric guard or release criterion is changed.

## Latest exact-head QA review: 29 November 2026

At parent commit [`369d8a2`](https://github.com/YellowBrokeIt/LinkScribe/commit/369d8a2947123f1c0fb8dcebfb8d2824e5a05741), the standard unit/API matrix, fresh Linux launcher, actual Tiny upload pipeline, browser QA and candidate-artifact workflow completed successfully. The independent language QA did **not** pass: [run 46313691720](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46313691720) completed the real Ollama evaluation but exited with 5 automatic passes, 4 review flags and 3 errors. The three errors were the Bitcoin-amount case and both long-form translation cases; the numeric guard correctly rejected a model conversion of `5,000 sats` to `5,00.000 sats`. The long-form outputs also contain mistranslated or incomplete content.

The same run's smoke integration says execution `PASS`, but marks semantic quality `unreviewed`. Its captured English-to-Greek output mistranslates “transcript”; the English summary copies the instruction phrase `A concise factual summary of the transcript content in English, at most 8 key points`; the Greek summary repeats partial points. A completed HTTP/model response is not a quality pass. The raw artifact is retained as workflow artifact `15331401374`; the independent QA failure remains a release blocker. The default model, prompt, context, numeric guard and acceptance criteria are not being relaxed.

## Current source-link follow-up

The follow-up in this commit fixes `url.path.strip("/")` accepting malformed repeated-slash aliases as valid video IDs. Its exact production parser and no-network regression tests passed locally (38 tests). This narrow parser correction does not establish live provider availability. No hosted rerun was dispatched for this parser-only change because the parent already has full platform/browser/package results and the expensive Ollama job would not resolve this path-normalization risk; exact-new-commit hosted verification is therefore not claimed.

## Current summary-output follow-up

The 29 November real Ollama artifact exposed an accepted instruction echo in the summary field: `A concise factual summary of the transcript content in English, at most 8 key points`. The current follow-up rejects that exact template after Unicode/whitespace normalization while retaining legitimate summaries that quote the words inside a sentence. Four focused function-harness tests pass locally. This guard does not establish semantic quality, repair the repetitive Greek summary, or fix the three translation errors. No model, prompt, schema or acceptance threshold is changed; no expensive model rerun was dispatched for this narrow validation guard.

## Historical integrated state: 28 November 2026

The completed application and speaker evidence is saved in
[checkpoint 6b779db](https://github.com/YellowBrokeIt/LinkScribe/commit/6b779dba8d0ac9a1b099628eadb98db7ad8d894e).
The production application files at `f2ebd04` are identical to the integrated
`d62df26` files. The complete [d62 hosted record](hosted-d62df26-complete-2026-11-28/README.md)
and [final f2 status](f2ebd04-final-status-2026-11-28/README.md) distinguish exact
execution results from quality approval.

- Current f2 Linux/Python suites passed **846 tests and 54 subtests**; Windows
  and macOS passed **840 and 54 subtests**, with six Linux process controls
  skipped. Browser passed **35/35**; checkout/actual ZIP installation, actual
  upload and Ollama execution jobs completed. These are results for f2, not a
  claim that later source changes have already run remotely.
- The actual two-reader speaker application pipeline completed with one ordinary
  transcription, same-engine fixed-text timing, actual recognizer release,
  durable SQLite and all exports. Original acoustic thresholds pass: **221/258
  assigned core samples (85.66%)**, **100% matched purity among assignments**,
  and two speakers. Thirty-seven core samples and seven saved groups remain
  unassigned. The [complete original result](hosted-speaker-f2ebd04-2026-11-28/README.md)
  preserves the failed GitHub status, caused by an incorrect constructor-thread
  expectation. The separately reviewed offline correction expects the actual
  pinned default zero while keeping the original source-enforced four-CPU
  launch constraint. No effective native thread measurement is claimed.
- The maintained checker correction now has a
  [new source-bound future plan](asr-speaker-constructor-followup-2026-11-28/README.md),
  35 passing focused controls and a passing no-model preflight. Previous plans,
  failed reports and acceptance criteria remain unchanged.
- Full review of the default model's original twelve exposed translations at
  the identical language source found **nine major errors and three acceptable
  outputs**. The [complete source/output/criterion review](default-qwen-d62-meaning-review-2026-11-28/README.md)
  remains a release blocker, including errors that automatic execution checks
  missed. Faithful summaries, broader Greek/English speech meaning and complete
  application resource fit also remain open.
- A narrow numeric-consistency guard now rejects changed, added, or dropped
  English/Greek numeric values before a translation is marked complete, while
  accepting locale-correct decimal/grouping changes. It does not validate
  currency, units, names, negation, grammar, or overall meaning; the twelve-case
  model review above remains a release blocker. See the
  [numeric-preservation evidence](translation-numeric-preservation-2026-11-29/README.md).
- The full Dailymotion recording and fixed late-dialogue checks passed; the
  other five live URL attempts were blocked by provider sign-in/access rules.
  These failed acquisitions remain visible and no restriction was bypassed.
- The prospective translation grammar checker compiled successfully, but its
  header verification stopped before parser sanity or model calls. The
  [retained build and exact five-header diagnosis](grammar-v2-retained-build-2026-11-28/README.md)
  support a separate bounded continuation. Compilation is not grammar or
  translation-quality approval. The unused fresh language validation sets
  remain unopened.

These updates change current status and correct one QA expectation. They do not
weaken the release gates or approve a model replacement. The historical records
below remain intact; their counts and failed experiments belong to their named
source checkpoints.

## Preserved checkpoint history

The [28 November checkpoint recovery](checkpoint-recovery-2026-11-28/README.md)
reconciles the completed hosted results for published commit
`dc0985dabaacdbeedd1d55daf0351ea6bda69d84`. At that status check there were no
queued or running repository workflows. These results apply to that commit;
they do not verify subsequent changes. Recovery commit `002d8fc` subsequently
passed 613 tests in all five hosted configurations, 30 browser checks, actual
speech and Ollama integrations, and installation from its actual candidate ZIP.
These structural results do not approve generated meaning.

Source highlights have now been rebuilt with independently frozen English/Greek
text cases and integrated through persistence, edits, exports, validated backups
and batch recovery. The integrated local suite passed 652 tests and 32 subtests.
The [new source-highlights record](source-highlights-2026-11-28/README.md) and
[Vimeo provider correction](provider-followup-2026-11-28/README.md) identify exact
tested files and limitations. Their subsequent hosted results are recorded below;
earlier unrecovered conversational resource claims still are not evidence.

At the next published checkpoint `f12afd8`, all five hosted configurations
passed 652 tests and 32 subtests; fresh installation from checkout and candidate
ZIP, actual upload and real-Ollama execution also completed. Chromium passed
31/32 checks and exposed a test-selector race before saved-highlight generation.
Independent editor review then found stale input handlers after generation and
edits lost during pending saves/opens. Those fixes and explicit browser cases
are being verified in the follow-up candidate. The
[integrated checkpoint record](integration-2026-11-28/README.md) preserves the
failed check and actual per-provider results.

The follow-up also declares the public-video transport that provider QA had
installed separately, and evaluates aligned speech decoding against the exact
Dailymotion late-dialogue regression. Local Vimeo and short quiet-speech results
are not substitutes for that hosted regression. The
[summary experiments](summary-followup-2026-11-28/README.md) and
[translation experiment](translation-followup-2026-11-28/README.md) retain newly
observed meaning/coverage errors and output-limit failures; no language candidate
was promoted and unused frozen validation sets remain unopened.

The corrected `929cf2d` browser run passed all **34 checks**, including actual
pending-open persistence, and all five hosted suites passed **678 tests and
32 subtests**. Fresh checkout, actual candidate ZIP and actual Tiny upload passed;
the default Ollama run completed twelve cases with five automatic passes and
seven review flags. These execution results do not approve generated meaning.

Broader independent review subsequently rejected both universal word-alignment
speech candidates: the two-second heuristic omitted real commands, and disabling
only that heuristic restored them but introduced other word/name errors and
punctuation-only output. Production restores the exact prior application file.
The [official-film and ablation record](asr-official-tail-2026-11-28/README.md)
retains all scoped successes and failures. The separate restored-policy tail
checker preserves the original windows and never approves the rejected candidate.
The next package also declares the previously missing SOCKS dependency. Local
combined verification passed **685 tests and 32 subtests**; the next exact source
checkpoint still requires its hosted results.

The [Qwen Instruct refresh](model-refresh-2026-11-28/README.md) completed all six
exposed development translations within its process budget, but independent
review found three major English-to-Greek errors. It is rejected as a translation
replacement; no summary or heldout validation followed that failure.

The restored-policy checkpoint `745554b` has now completed hosted verification:
all five platform/Python suites passed **685 tests and 32 subtests**, Chromium
passed **34/34**, and fresh checkout, actual candidate ZIP installation and actual
Tiny upload passed. The ZIP installed `socksio` through its base requirements.
Default Ollama completed all twelve cases with five automatic passes and seven
review flags; generated meaning remains unapproved. All six live provider
attempts failed during acquisition, leaving the restored speech-tail check
unexercised. Silence and actual white-noise rejection passed. The
[exact hosted record](integration-2026-11-28/hosted-745554b/checkpoint.json)
retains the underlying reports and artifact identities.

The separate [M2M100 screen](m2m100-followup-2026-11-28/README.md) also failed
translation acceptance. Native CPU execution completed within its resource
budget, but output changed transcription to translation and collapsed distinct
people while omitting a role. It was not integrated or sent to fresh validation.

The [Parakeet screen](parakeet-screen-2026-11-28/README.md) completed the eight
exposed speech cases within its CPU/memory bounds, but four had major meaning
errors. A separately frozen preprocessing comparison and single legacy-frontend
ablation preserved the same major-error count, although one Greek omission was
recovered. Neither recognition profile was adopted.

The [Gemma 4 six-case screen](gemma4-screen-2026-11-28/README.md) initially had
five acceptable translations and one minor issue. Its subsequent
[twelve-case exposed regression](gemma4-exposed-v2-2026-11-28/README.md) had
**seven major, three minor and two acceptable** outputs;
all four long cases had major errors. Standalone execution used 5870.6 MiB peak
sampled RSS and completed normally, which does not offset the meaning failures
or establish whole-application resource fit. Fresh v3 validation remains unused.

The new [translation-script guard](translation-script-guard-2026-11-28/README.md)
rejects newly introduced non-Latin/non-Greek words unless an exact normalized
letter run already occurs in the source. Replaying the twelve retained outputs
rejects three corrupted translations without any new model request or alteration
to the originals. This guard cannot identify the other meaning errors and does
not approve the candidate. Independent review also caught and fixed false
rejections of name apostrophes and mathematical notation. The combined local
suite, including the new hosted-speech harness controls, passed **717 tests and
54 subtests**. The subsequent exact-checkpoint hosted results are recorded below.

A [single native-thinking ablation](gemma4-thinking-ablation-2026-11-28/README.md)
also failed the original telescope loan/material criteria, despite a complete
normal response within the unchanged limits. No additional cases or production
switch followed that failure. The
[Qwen native speech preparation](qwen3-asr-screen-2026-11-28/README.md) froze eight
unchanged full recordings, pinned CPU runtime, raw token/EOS evidence and a
sampled process-group limit before the actual run described below.

The `a4ca88e` checkpoint completed all ordinary hosted application workflows:
Ubuntu and independent Python 3.11/3.13 passed **717 tests and 54 subtests**;
Windows and macOS passed **715 tests and 54 subtests**, skipping only two
Linux-specific owned-process-group harness controls. Chromium passed **34/34**
with no JavaScript page errors, fresh checkout and actual generated ZIP
installation passed, and the actual Tiny upload completed its pipeline. Default
Ollama completed all twelve cases with five automatic passes and seven review
flags; generated meaning remains unapproved. The [exact record and original
reports](integration-2026-11-28/hosted-a4ca88e/checkpoint.json) retain source and
artifact identities. No fresh provider attempt was made at this checkpoint.

The initial Qwen workflow failed expression validation before any job or model
attempt. A [separate path-setup correction](qwen3-asr-hosted-env-followup-2026-11-28/README.md)
left the original helper, inputs, model and decoder unchanged. Its isolated
`7ee0c7f2` hosted run then completed all eight clips, with 4545.9 MiB sampled
process-group RSS and 5025.7 MiB worker high-water RSS under the 6144 MiB cap.
Independent [meaning review](qwen3-asr-hosted-results-2026-11-28/README.md)
found **six major errors and two acceptable results**, including major errors
in all five Greek clips. It is rejected for adoption. This recognizer-only
screen does not establish timestamps, speaker integration, fresh validation or
whole-application resource fit.

The official [Krikri six-case translation screen](krikri-screen-2026-11-28/README.md)
completed all original cases with verified native prompts, normal stops and
unloads. Independent review found **five acceptable outputs and one major
error**: Nikos and Eleni became the localized names Nick and Helen. Their roles
and the distinction from Elena survived, but the name-preservation criterion
still fails. The standalone run took 110.945 seconds and peaked at 5533.7 MiB
sampled concurrent RSS under the 6144 MiB limit. It is not approved for promotion
or broader validation. The separate [generic name-instruction clarification](krikri-name-preservation-2026-11-28/README.md)
also completed all six cases but retained the identical Nick/Helen substitutions:
again **five acceptable and one major error**. The actual changed prompts were
verified. It took 113.511 seconds with 5538.5 MiB sampled concurrent RSS. Neither
profile progressed to broader validation; the original baseline, criteria and
failed setup-check attempt remain preserved.

The [full large-v3 hosted screen](large-v3-hosted-results-2026-11-28/README.md)
completed all eight original recordings on isolated commit `73b75b45`, using the
unchanged production recognition policy. It used 3096.65 MiB worker high-water
RSS and completed its recognition calls in 136.213 seconds. Independent review
found **four major, one minor and three acceptable** results: several meanings
improved, but three name errors and a malformed concessive relationship remain.
It is not approved for adoption. A native segment also ended at 7.0 seconds for
6.54 seconds of audio. The raw overrun remains unchanged in the evidence. The
separate [production timing correction](asr-timing-boundary-2026-11-28/README.md)
caps valid native endpoints at the full recording duration and quantizes subtitle
cues inward, removing the artificial 100-millisecond extension. It preserves
TXT/JSON and saved/batch warnings when a subtitle interval is unrepresentable.
The eight-record retained-output replay verified actual full WAV decoding,
unchanged text and decoder requests, 40 export files, SQLite persistence and
backup restoration. This is not new acoustic inference or meaning approval.
The combined local suite passed **753 tests and 54 subtests**. The subsequently
published `00567db` source passed all ordinary hosted workflows: Ubuntu and
Python 3.11/3.13 passed 753 tests plus 54 subtests; Windows/macOS passed 749 tests
plus 54 subtests with four Linux-only harness controls skipped. Chromium passed
34/34, and fresh checkout, actual ZIP installation and actual audio upload passed.
Default Ollama completed twelve cases with five automatic passes and seven review
flags; meaning remains unreviewed. All six live provider acquisitions failed,
while exact-silence and actual noise rejection passed. The [exact record](integration-2026-11-28/hosted-00567db/checkpoint.json)
retains these results and the upstream check confirming that the latest published
downloader was already installed. Later source edits need their own verification.

The [completed rejected Qwen workflow](qwen3-asr-workflow-retirement-2026-11-28/README.md)
is archived to prevent an identical expensive experiment from restarting merely
because its setup correction is integrated. Its original plans, helper, criteria,
inputs, outputs and published QA commit remain unchanged. Historical contract
tests verify the archived source; all ordinary application workflows remain active.

The [warning-visibility repair](processing-warnings-2026-11-28/README.md)
fixes a separate user-visible inconsistency: completed transcripts retained
enhancement/export warnings in SQLite, but batch history and the saved editor
hid them after restart. Batch detail/history now report completed items with
warnings, affected rows show their notes, and the editor restores and refreshes
them. Controlled 20-item expiry/restart and fresh-process checks passed without
repeating source or model work. Independent source review passed; the combined
local suite passed **757 tests and 54 subtests**. Actual hosted execution of the
new browser restart case is still required.

The [completed `7a53991` record](integration-2026-11-28/hosted-7a53991/checkpoint.json)
now verifies all ordinary workflows for that warning repair. Ubuntu and Python
3.11/3.13 passed 757 tests plus 54 subtests; Windows/macOS passed 753 plus 54 with
four Linux-only harness skips. All 35 browser checks passed, with the original
34 retained, actual server restart and independently inspected desktop/mobile
warnings. Fresh checkout, actual source ZIP, actual upload and default Ollama
execution passed. The twelve language cases remain five automatic passes and
seven review flags, with meaning unreviewed.

Of six individual provider fixtures, the complete 734.15-second Dailymotion
recording passed download, normal Small recognition, SQLite, exports, cleanup
and restart recovery. The other five failed acquisition. A subsequent actual
mixed batch could not reacquire Dailymotion and also failed its YouTube item.
The [independent diagnosis](live-source-diagnosis-7a53991-2026-11-28/README.md)
separates that acquisition failure from application batch logic. It also confirms
that the world-changed phrase exists in raw and saved output at 509.18–520.18 s,
while the unchanged broad 510–529 s full-containment anchor fails. The original
checker remains 27/28; a separate diagnostic reports four lexical matches without
regrading timing. No production timestamp shift or ASR repair is established.

The [next provider repair](provider-metadata-reuse-2026-11-28/README.md)
reuses the resolved metadata that passed the single-video, duration and size
checks, avoiding a second extraction. It rejects unresolved results and extra
URLs/entries before download. Independent review and 104 focused tests passed,
including the installed yt-dlp processing route with network access forbidden.
The combined local suite passed 777 tests plus 54 subtests with unchanged source
hashes. Hosted verification is required; no live-provider recovery is claimed.

The [source-name detector screen](name-span-detector-screen-2026-11-28/README.md)
tested one pinned multilingual PERSON detector on the original six development
sources, without translation or masking. All six calls completed in 17.558 seconds
with 2492.2 MiB sampled RSS and verified cleanup. Independent pre-output span
criteria matched five of six cases and twelve of thirteen person mentions. The
remaining span included the Greek article in `Η Μαρία`, so the raw profile is
rejected for masking. Its full inputs, raw outputs and pre-inference harness
corrections are preserved. This does not approve a translation candidate or
change production defaults; fresh validation remains unused.

The separate [source-boundary follow-up](name-boundary-normalizer-2026-11-28/README.md)
passed its limited offline development comparison: six sources and all thirteen
person mentions match the same pre-output annotations, with only the oversized
article/name span adjusted. All fifty mechanical controls and unchanged-source
checks passed. Four semantic ambiguity/limitation examples remain explicitly
unaccepted as safety claims; this is not approval of unattended name protection.
No detector rerun, masking, translation or production change occurred in that
follow-up. The raw detector rejection and earlier Krikri failures remain unchanged.

The completed [provider checkpoint `6de3fad`](integration-2026-11-28/hosted-6de3fad/checkpoint.json)
passed all ordinary hosted workflows: 777 tests plus 54 subtests on Ubuntu and
Python 3.11/3.13; 773 plus 54 with four Linux-only skips on Windows/macOS;
35 browser cases; fresh checkout/ZIP installations and actual upload. The full
Dailymotion recording passed both individually and in the mixed batch, with
restart recovery. Five other individual sources failed acquisition. The unchanged
single-source tail checker passed 28/28, while the prior 7a failure stays 27/28.
No ASR policy changed, so this does not establish a timing repair or consistent
provider recovery.

The [default-model meaning review](default-qwen-meaning-review-2026-11-28/README.md)
found nine major errors and three acceptable cases in the already-published
7a53991 twelve-case output. Five exact source/criterion/output comparisons bind
to 6de3fad: two retain major errors and three remain acceptable. Seven current
outputs differ and were not regraded. Two historical automatic-pass cases had
major meaning failures; execution and lexical flags do not approve translation.

The [source-name marker screen](krikri-source-name-protection-2026-11-28/README.md)
completed two calls before its required first-failure stop. The first restored
translation had a minor fluency issue without material meaning loss. The second
rewrote all six exact markers, so the strict guard rejected it and produced no
restored or accepted translation. Four cases were not run. The failed stage,
worker exit 1, 65.990-second duration, 5562.9 MiB sampled RSS and successful
owned-process cleanup are retained.
It is not a successful six-case screen or a production feature.

The separate [compact empty-tag screen](krikri-compact-tag-screen-2026-11-28/README.md)
completed all six original development cases once, retaining all thirteen name
mentions and passing its execution/resource contracts. Independent meaning
review found **two acceptable outputs, three minor errors and one major error**:
the explicitly feminine subject in the Greek negation passage became `he` in
two continuing propositions. Exact name restoration therefore did not preserve
all statements about that person. This candidate is rejected. Its 139.865-second
generation phase peaked at 5548.7 MiB sampled owned-process RSS, with successful
unload and cleanup; those measurements do not approve meaning or whole-app fit.
The [preparation record](krikri-compact-source-name-protection-2026-11-28/README.md)
also preserves the initially missed closing-tag guard and its reviewed fix.

A separate [summary feasibility proposal](krikri-summary-feasibility-2026-11-28/README.md)
has retained the first two already-exposed English/Greek summary sources and
their original criteria. Pure source/request-layout checks establish that both
complete timestamped excerpts fit the existing direct-summary branch. The
[independent prospective review](integration-2026-11-28/summary-feasibility-review.json)
finds no preparation blocker, but no native model execution or summary-quality
approval is recorded in that proposal. The planned English-first semantic gate
must pass before its Greek case may run. Fresh validation remains unused.

The subsequent [visible paired-name screen](krikri-visible-name-tag-screen-2026-11-28/README.md)
stopped after its first response changed the protected spelling of Maria. The
guard rejected it before restoration, and five cases remained unrun. The
separate [first actual summary screen](krikri-summary-screen-2026-11-28/RESULTS.md)
passed its native execution checks but failed independent English meaning
review: the paragraph copied `concise factual summary` from the prompt example,
and a key point weakened the requirement to check each quotation with its
speaker. Greek remained unrun. The original source, criteria and failures are
preserved while isolated source-only corrections are reviewed.

The [fixed-text timing stage](post-asr-alignment-diagnostic-2026-11-28/README.md)
completed five full retained inputs with zero new recognition calls, preserving
every source string. Its original global fallback reverted all 86 film segments
after a 0.26-second conflict. A separately frozen [offline correction](post-asr-local-projection-2026-11-28/README.md)
restores only the two incident segments and leaves four short results unchanged.
Independent review verified all exports, source identities and ordered physical
intervals: six of six existing segment anchors pass, while only three of six
word anchors pass. Eight film segments have no usable optional word evidence,
and large timing movements elsewhere still need acoustic assessment. This is
limited reliability evidence, not recognition-quality or production approval.

## Next integration candidate

The [speaker-timing integration](asr-speaker-timing-integration-2026-11-28/README.md)
keeps ordinary recognition at `word_timestamps=False` and performs optional
fixed-token timing only after that generator has finished. It preserves the full
decoded source, native text/tokens/window offsets and recognized strings. Invalid
or conflicting optional estimates retain original intervals; timing and speaker
failures preserve the original transcript and durable warnings. Production now
releases the recognizer before speaker inference, and retains its existing full
audio-model release before text inference. Unsupported timing-runtime versions
retain ordinary recognition with a visible fallback. Actual hosted integration
and the whole-machine/long-recording limits remain separate gates.

The [summary prompt-only result](krikri-summary-schema-prompt-2026-11-28/RESULTS.md)
removed a copied example paragraph but still omitted the required specific
per-quotation review. Its single English case remains rejected and Greek unrun.
The production candidate takes only the three generic example-value removals;
context, schemas, grounding instructions, point count, default model and unload
logic remain unchanged. That narrow filler fix does not approve summary meaning.
The [source-only action-preservation assessment](summary-action-preservation-feasibility-2026-11-28/README.md)
does not support another current summary mechanism: complete verbatim passages
already exist as accurately labeled source highlights, and do not establish
faithful concise summarization.

The [source-spelling-context translation result](krikri-source-spelling-screen-2026-11-28/RESULTS.md)
has one independently acceptable case and one protocol rejection, followed by
four unrun cases. The second actual response omitted all required markers and
substituted Nick/Helen for the original names. Root reproduced the guard failure,
verified all 133 execution bindings and 429 resource samples, and approved no
model switch, repair or fresh validation. A failed two-call stage is not a
completed six-case quality result.

The next exact full-tree candidate archive also exceeds the prior 2,000-member
sanity limit. The extraction check now has an explicit 5,000-member bound, with
a rejection control above it and a required-file check for `asr_timing.py`. The
100 MiB compressed and 300 MiB extracted limits, provenance/hash checks and all
path/symlink protections remain in force. Actual candidate-ZIP installation
still must pass for the newly published application commit.

## Acceptance gates

The current combined local candidate passed **834 tests and 54 subtests in
11.55 seconds**. The [record](integration-2026-11-28/speaker-timing-local/maintained-suite/verification.json)
binds the unchanged tested source. The preceding five collection errors and
the explicit `tests/` discovery correction are retained separately. These new
local results do not replace the exact earlier hosted results in the table.

| Area | Required evidence | Current position |
| --- | --- | --- |
| Installation | Fresh installation, actual launcher, health and homepage; supported-platform checks | At `6de3fad`, Ubuntu and independent Python 3.11/3.13 passed 777 tests and 54 subtests; Windows/macOS passed 773 tests and 54 subtests with four Linux-only harness controls skipped. Fresh Linux checkout and all six actual candidate ZIP installation/startup checks passed. Ordinary requirements provide both the public-video transport and SOCKS dependency. |
| English and Greek ASR | Real licensed speech through upload, reviewed words/names/numbers, ordered timestamps, persistence and exports | Native development and fresh Auto/Turbo recordings passed integrated checks with retained word errors. Small VAD-off development remains two acceptable, three minor, three major; default Auto/Small also passed two Greek app workflows without changing those hypotheses. A seven-input paired comparison now rejects the identical noise hallucination while preserving all four ordinary/20 dB quieter English/Greek transcripts and timings. Quiet English genuinely exercised the second speech detector. Later Parakeet profiles retained four major errors each; native Qwen retained six major errors; full large-v3 retained four major, one minor and three acceptable results. None is adopted. These are development regressions, not an accuracy guarantee. |
| Translation | Faithful actors, quantities, negation and conditions on frozen validation passages; original preserved on failure | No new default is approved. At `6de3fad`, the actual default model completed all 12 hosted corpus cases with five automatic passes/seven review flags, no execution errors, and no general semantic approval. A separate review found nine major errors/three acceptable outputs at 7a53991; five identical current outputs establish at least two major errors and three acceptable cases. The other seven current outputs were not regraded. Whole-result identity detection prevents copied English from being advertised as Greek; the new script guard rejects newly introduced unsupported writing systems while preserving the original transcript. Neither guard verifies meaning. The retained Hy-MT3, Qwen, M2M100 and expanded Gemma candidates all have material meaning failures. Fresh v3 validation remains unused in the published evidence. |
| Summaries and chapters | Actual model, factual source-grounded content, valid chapter times, complete storage/export path | The eight-point prompt/schema/local contract passes two actual final/direct checks, with five earlier English map/reduction responses explicitly replayed. English long output was acceptable, but the direct consent output contained a malformed amount. A fully live Greek long run failed with HTTP500/runner EOF during prompt-cache saving after repeated weak reductions. The next actual run still misstated the consent amount and changed planned returns/feedback to completed actions. Its strict 700/399-character note experiment was rejected: Greek notes also end midword despite valid JSON/stop. Published source retains the model-lifetime fix. Hosted text runs completed but do not approve meaning. This gate remains separate from source highlights. |
| Source highlights | Verbatim text/time fidelity, useful selection on frozen English/Greek sources, complete storage/edit/export/backup path | Rebuilt selector passed six development cases (25/25 declared coverage goals) and four previously unseen frozen cases (18/18 goals), preserving original words/times with no declared context omissions. Both failed development iterations remain retained. At `6de3fad`, actual-upload and saved-highlight generation, source navigation, edits/regeneration and nonnull-highlight backup/restore passed Chromium. Short sources are explicitly uncondensed. These internal fixtures do not establish arbitrary-recording coverage, ASR accuracy or speaker attribution. |
| Speaker labeling | Actual acoustic inference on repeated and distinct voices, silence, short and mixed turns; anonymous labels and honest uncertainty | Public-model inference passed fresh one-/two-/three-reader checks. Actual two-reader upload through Small ASR, conservative word alignment, SQLite and all exports passed; uncertain words retain warnings. Greek/noisy/overlapping-meeting accuracy is not established. |
| Sources | Actual link-to-transcript processing for advertised providers, recognizable content, persistence, exports and cleanup | At `dc0985d`, unseeded hosted processing of the complete 734.15-second Dailymotion film passed storage/export/recovery checks; silence and actual white noise were correctly rejected. Original YouTube/Vimeo access failures remain retained. A separate official YouTube full-film follow-up obtained metadata but media download failed HTTP403 locally. Preserving an explicitly supplied public Vimeo player route fixed an application rewrite bug; an 888.07-second permitted recording passed download/full Small ASR/SQLite/exports/cleanup/restart on frozen `002d8fc` plus that parser correction. Suspicious repeated phrases and low language confidence leave semantic accuracy open. At `7a53991`, one complete Dailymotion fixture passed the normal pipeline and restart; five other single-source fixtures failed acquisition, and Dailymotion could not be reacquired inside a later mixed batch. At `6de3fad`, Dailymotion passed both individually and in the mixed batch with restart recovery; the other five individual acquisitions failed. The provider gate remains open. |
| Batch recovery | Continued processing after one failed item; persistence and restart without duplicating saved work; correct batch downloads | At `dc0985d`, deterministic process-interruption tests and the actual hosted Dailymotion-success/YouTube-failure batch passed. Stored transcripts and batch ZIP contents survived a fresh-process restart. The latest `6de3fad` actual mixed batch also preserved the completed Dailymotion transcript alongside the failed YouTube item through restart and batch export. |
| Library and backups | Browser search/edit/download/delete, invalidation of stale AI output, backup/restore and malformed-backup handling | Hosted integration covers source-hash validation, atomic rejection of fabricated excerpts, stale-data invalidation, damaged optional highlights, version2 backups and legacy version1 imports. At `6de3fad`, actual Chromium verified corrections after generation, preservation during saves/opens, saving to the original record while leaving another record unchanged, and backup/restore with actual nonnull highlights. The additional actual-restart case preserves processing warnings in batches, editors and downloaded backups. |
| Browser usability | Desktop and mobile layout, consent/errors, job polling, result display, downloads and setup diagnostics | At `6de3fad`, hosted Chromium passed 35/35 checks with actual speech recognition and no JavaScript page errors, including 1440/390/320-pixel layouts. Persisted warning visibility and clean-record clearing after a real server restart also passed. All eight recorded source hashes match the checkpoint. The unchanged interface's representative `929cf2d` screenshots were independently reviewed. Prior 31/32 and 33/34 failures remain retained and their corrections were rerun. Link/batch UI fixtures remain controlled and separate from actual provider evidence. |
| Resource use | Measured CPU/memory for the default speech model plus optional enhancements on a modest machine | Actual 34.635-second Small/public-speaker/default-Qwen workflow at `a3b8652` completed in 59.202 seconds, peaking at 4584.3 MiB concurrent RSS / 4576.3 MiB PSS. It passed a 6144 MiB process budget on a 9967.3 MiB host, with OS/browser headroom excluded; generated-text quality failed. The published long-summary recorder measures the two-response unload policy and available OOM counters; a later reported approximately 4.2 GiB highlights workflow has not been recovered and verified here. Earlier cache-save EOF is not a proven OOM kill; whole-machine 7.3 GiB fit and long-recording resource approval remain open. |

## Evidence rules

- A successful HTTP request or a nonempty model answer does not establish correct
  transcription, translation, summary, or speaker identity.
- Save actual outputs, configuration, model identities and source fingerprints.
  Keep structural checks separate from semantic review.
- Freeze validation inputs before candidate selection or output inspection. Once
  a case informs a fix, later runs are regression verification; use fresh cases
  for the next independent validation claim.
- Do not skip a failing provider or optional feature and report it as passed.
  Fix the cause, or document the verified scope and unresolved external blocker.
- Model access restrictions must be respected. Public, permissively licensed
  alternatives are acceptable; bypassing a gated model is not.
- Do not label the release v1.0 until the supported user workflows pass.

## Starting evidence

- [Recovered exact-commit hosted status and remaining work](checkpoint-recovery-2026-11-28/README.md)
- [Rebuilt source-highlights development, first frozen validation and limitations](source-highlights-2026-11-28/README.md)
- [Vimeo player correction, actual full pipeline and precise remaining provider failures](provider-followup-2026-11-28/README.md)
- [Hosted integrated checkpoint, actual browser failure and editor race fixes](integration-2026-11-28/README.md)
- [Aligned-ASR comparison and explicit remaining tail verification](asr-vimeo-followup-2026-11-28/README.md)
- [Official-film comparisons and rejected alignment policies](asr-official-tail-2026-11-28/README.md)
- [Source-cited summaries, source-first repair and projection failures](summary-followup-2026-11-28/README.md)
- [Repeated baseline translation errors and rejected reasoning profile](translation-followup-2026-11-28/README.md)
- [Rejected Qwen Instruct translation refresh](model-refresh-2026-11-28/README.md)
- [Rejected dedicated M2M100 translation screen](m2m100-followup-2026-11-28/README.md)
- [Rejected Parakeet recognition and frontend comparisons](parakeet-screen-2026-11-28/README.md)
- [Gemma 4 six-case development screen](gemma4-screen-2026-11-28/README.md)
- [Rejected expanded Gemma 4 translation regression](gemma4-exposed-v2-2026-11-28/README.md)
- [Rejected one-case native-thinking ablation](gemma4-thinking-ablation-2026-11-28/README.md)
- [Prepared native CPU Qwen speech screen](qwen3-asr-screen-2026-11-28/README.md)
- [Rejected actual Qwen speech run and independent meaning review](qwen3-asr-hosted-results-2026-11-28/README.md)
- [Completed application workflows at a4ca88e](integration-2026-11-28/hosted-a4ca88e/checkpoint.json)
- [Official Greek-specialist model research](greek-specialist-research-2026-11-28/README.md)
- [Krikri six-case translation screen and exact name-substitution failure](krikri-screen-2026-11-28/README.md)
- [Rejected generic name-instruction clarification](krikri-name-preservation-2026-11-28/README.md)
- [Full large-v3 actual outputs, independent review and native timing overrun](large-v3-hosted-results-2026-11-28/README.md)
- [Physical recording boundaries, subtitle exports and retained-output replay](asr-timing-boundary-2026-11-28/README.md)
- [Completed rejected Qwen workflow archive](qwen3-asr-workflow-retirement-2026-11-28/README.md)
- [Durable batch and saved-editor processing warnings](processing-warnings-2026-11-28/README.md)
- [Source-name detector research and frozen plan](name-span-protection-research-2026-11-28/README.md)
- [Rejected raw name-detector screen and independent exact-span review](name-span-detector-screen-2026-11-28/README.md)
- [Limited source-boundary follow-up and explicit ambiguity limits](name-boundary-normalizer-2026-11-28/README.md)
- [Hosted processing-warning behavior and selected screenshots](processing-warnings-hosted-2026-11-28/README.md)
- [Current full-source diagnosis without regrading its failed timing check](live-source-diagnosis-7a53991-2026-11-28/README.md)
- [Reuse of validated provider metadata and independent contract review](provider-metadata-reuse-2026-11-28/README.md)
- [Default-model meaning review and exact current-output comparison](default-qwen-meaning-review-2026-11-28/README.md)
- [Rejected source-name marker experiment with four cases unrun](krikri-source-name-protection-2026-11-28/README.md)
- [Rejected complete compact-tag translation screen](krikri-compact-tag-screen-2026-11-28/README.md)
- [Compact-tag preparation and preserved initial guard failure](krikri-compact-source-name-protection-2026-11-28/README.md)
- [Prospective English/Greek summary feasibility without model execution](krikri-summary-feasibility-2026-11-28/README.md)
- [Rejected visible paired-name screen, with five cases unrun](krikri-visible-name-tag-screen-2026-11-28/README.md)
- [Rejected actual English summary screen, with Greek unrun](krikri-summary-screen-2026-11-28/RESULTS.md)
- [Fixed-text timing stage and original global fallback failure](post-asr-alignment-diagnostic-2026-11-28/README.md)
- [Localized conflict fallback and complete retained-output review](post-asr-local-projection-2026-11-28/README.md)
- [Translation writing-system corruption guard and retained-output replay](translation-script-guard-2026-11-28/README.md)
- [Published evaluation and limitations](evaluation-2026-11-26/README.md)
- [Real native speech evidence](asr-2026-11-26/README.md)
- [Public speaker model and integrated app evidence](speaker-evaluation-2026-11-26/README.md)
- [Actual browser, provider and VAD diagnosis](browser-provider-2026-11-26/README.md)
- [Full-recording VAD-off follow-up and exact-silence failure](asr-vad-off-2026-11-26/README.md)
- [Hosted exact-zero correction and nonzero-noise failure](asr-zero-noise-2026-11-26/README.md)
- [Paired no-speech guard and quiet-speech evidence](asr-speech-evidence-2026-11-26/README.md)
- [Default Auto/Small Greek path](asr-default-auto-2026-11-26/README.md)
- [Actual public-caption access attempt](public-captions-2026-11-26/README.md)
- [Local translation comparisons and retained failures](translation-models-2026-11-26/README.md)
- [Summary regressions and frozen validation](summary-2026-11-26/README.md)
- [Model lifetime and memory measurement scope](model-memory-lifecycle.md)
- [Complete actual workflow: resources, outputs and quality failures](full-workflow-2026-11-26/README.md)
- [Draft PR #2](https://github.com/YellowBrokeIt/LinkScribe/pull/2)
- [Verified starting commit](https://github.com/YellowBrokeIt/LinkScribe/commit/d841d044dd00e58ab2ced4cd8ec26cae40f42ea8)

This file records work in progress. It is not a release approval.


The first video-recording guard candidate `3c895fa` was superseded after source inspection found double-escaped raw-regex boundaries before its tests were counted. The corrected follow-up uses actual regex boundaries and adds request-builder tests that would fail if the conditional video hint did not match. Only the corrected exact-head test results may be counted.


## Greek-to-English personal-name boundaries — 30 November 2026

The exact-head default-model run [46341495098](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46341495098)
completed the twelve frozen translation cases with **6 automatic passes, 3
review flags and 3 errors**. Its owned Greek-to-English smoke translated
“Ο Νίκος” as “The Nikos”. The frozen two-person case shortened Ελένη to “Ele”
while rendering Έλενα as “Elena”. The lexical indicator flagged the missing
Eleni form, but the application still saved the output as a completed
translation. The actual Ollama artifact and hashes are retained in
[Greek name-boundary evidence](translation-greek-name-boundaries-2026-11-30/README.md).

The new candidate adds conditional guidance when a Greek definite article
immediately precedes a capitalized Greek name. A narrow guard rejects the
English “the” before that name's conservative transliteration, and rejects a
shared-prefix shortening only when two distinct article-linked names share
that prefix and one complete peer is present. Complete distinct transliterations
and a different full English equivalent remain allowed. Eight synthetic tests
cover the two observed outputs and explicit limitations. These checks are not
general named-entity recognition or semantic translation approval. The
corrected video-recording note did produce “κατέγραψε 3 σύντομα βίντεο” in
the latest owned smoke, but the twelve-case language gate remains failed.

Exact-head cross-platform tests, browser, source archive, upload integration
and a fresh real-model evaluation are required. No model, provider restriction,
frozen corpus, resource cap or acceptance threshold changed. No v1.0 gate is
closed by this candidate.



## First exact-head correction attempt and diagnosis

The first production commit, 9b36b4a, did not pass its exact-head API matrix.
Workflow [46344704683](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46344704683)
failed three new focused tests on both Python 3.11 and 3.13: 1,119 existing/new
tests and 54 subtests passed, but the article-name context and both rejection
guards did not activate. The logs show the raw patterns retained doubled
backslashes for the word/space boundaries, so neither the Greek source matcher
nor the English target check matched the actual text. The dependent Ollama and
real-speech jobs were skipped; no model-quality result exists for that
candidate.

The corrected source now uses one actual regex boundary in the raw Greek
article pattern and one actual boundary in the English “the + name” check.
Six local matcher probes passed for the exact observed outputs, complete
Eleni/Elena, an alternate full equivalent, and the neuter common-noun control.
This local probe is not a substitute for the exact-head suite. Commit 9b36b4a
is superseded; only the corrected exact-head hosted results may be counted.

## Transcript-wide Greek-name guard follow-up — 30 November 2026

The latest exact-head language artifact is from parent 53ac500
([workflow 46341495098](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46341495098),
artifact 15343010659). The twelve-case Qwen 3 4B evaluation completed with
6 automatic passes, 3 review flags and 3 errors. The two long-form cases,
transcript terminology, Bitcoin amounts, and name/role outputs still contain
material errors; the artifact is explicitly semantic_quality: unreviewed.
The small bilingual smoke's successful status is integration evidence only,
not semantic approval.

During review of the new Greek personal-name guard, a segment-boundary gap was
identified: shared-prefix detection was scoped to one aligned ASR segment.
Names and their translated mentions may fall in different segments. The
production check now aggregates only the conservative article-linked Greek
name forms and English target words across the transcript for the shared-prefix
test, while keeping the article-to-English-"the" test aligned per segment. Two
new regressions cover shortened Ele across separate segments and acceptance
of complete Eleni / Elena across separate segments.

An isolated local function harness reproduced the old miss and verified the
new rejection plus complete-name compatibility. The exact-head cross-platform
suite is required to verify the committed production tests. This narrow guard
does not certify translation meaning, unmarked names, general transliteration,
or long-form completeness. No model, provider access, resource cap, corpus,
or acceptance threshold changed. The English/Greek language gate remains open.



## Frozen summary-corpus QA coverage — 30 November 2026

At parent `e879914`, the exact-head independent run [46354731328](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46354731328) completed 12 translation cases with 5 automatic passes, 4 review flags and 3 errors. Structural, fresh-install and real upload jobs passed; semantic translation quality remains unreviewed and failed the execution gate.

Review found that the real-model workflow did not invoke the existing frozen six-case English/Greek summary corpus, despite its summary smoke. The workflow now runs `tests/evaluate_summary_quality.py` in the same already-loaded Ollama job and retains `summary-evaluation.json` with the other JSON artifacts. This adds coverage for four short and two long (20-segment) summary cases, including actual prompts, outputs, source coverage, persistence, chapters and exports.

This is execution evidence only. The evaluator leaves summary meaning and fluency unreviewed; the six actual outputs require independent review. The default model, prompts, resource limits, frozen corpus and release thresholds are unchanged. No summary or v1.0 gate is approved by adding this run.


## Workflow-contract test failure and correction — 30 November 2026

The first exact-head run [Independent QA 46356803819](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46356803819) failed in the new workflow-contract test. Both Python 3.11 and 3.13 logs show the same IndexError: the test searched for a literal backslash-plus-n sequence, while the YAML contains an actual line break. The Ubuntu run had 1,129 other tests and 54 subtests pass before this single test failure. Because the independent QA model job depends on the unit/API matrix, the real upload and Ollama jobs were correctly skipped. Fresh Linux installation and browser QA completed successfully. The summary corpus was therefore not executed in this attempt.

The test now splits on the stable real-ollama-integration: job key without encoding a newline in the delimiter. This corrects the test harness only; the workflow command, corpus, model, and acceptance criteria are unchanged. The next exact-head run must pass the matrix before its real Ollama job can execute the six summary cases.


## Summary QA speaker-context coverage correction — 30 November 2026

The exact-head run [46357244552](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46357244552) completed the frozen six-case summary corpus but exited nonzero. Inspection of artifact \`15349279869\` showed that \`inspect_case()\` expected \`[timestamp] source text\`, while production \`_summary_prefix()\` correctly included \`[timestamp] [speaker=<JSON string>] source text\`. Indexed source reconstruction passed and actual requests contained the labels; the QA renderer omitted them, falsely failing the source-request check in all six cases.

The evaluator now renders the timestamp, exact JSON-encoded speaker annotation and original fragment before comparing it with the retained actual request. Five focused regressions cover quoted/newline labels, split segments, exact source coverage, missing characters, dropped labels and unlabelled compatibility. On the exact \`d38c9f0\` source archive, 43 targeted tests passed. Offline replay of the actual retained six-case artifact now shows four structural passes and two genuine failures: the short Greek quotation case timed out at 240 seconds, and the long Greek photo-archive case timed out on its first map request before all seven source groups were sent. The English consent, Greek workshop, English quoted-command and long English board-game cases pass the remaining structural checks.

This corrects the evaluator only. The Greek workshop output still has material grammar/fluency defects; the English consent summary is not sufficiently concise; the two Greek timeouts remain. All six outputs remain semantically unreviewed, and no summary/language gate is closed. No model, prompt, timeout, source, resource cap or acceptance threshold changed. See [retained-artifact replay and regression evidence](summary-quality-source-coverage-2026-11-30/README.md).


## Bounded summary generation follow-up — 30 November 2026

The exact-head run [46362631001](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46362631001) passed structural, installation and real audio-upload checks, but its 35-minute real-Ollama job was cancelled before final synthesis of the long Greek summary. The retained artifact shows seven map calls and two completed reductions generating roughly 441–1,545 and 866–1,125 tokens respectively, followed by a third reduction that disconnected. The full summary corpus took 1,548 seconds and did not complete.

A candidate now constrains map/reduce JSON notes to 420 characters and 384 output tokens, with independent character/byte rejection; direct/final outputs keep the existing 2,048-token budget. Request input remains 3,200 bytes. This is a bounded-generation experiment, not semantic approval. Exact-head tests and a new real-model run must verify Ollama's schema enforcement and the complete six-case corpus. Greek summary fidelity and translation errors remain open. See [bounded summary evidence](summary-bounded-output-2026-11-30/README.md).


## Bounded-summary exact-head test correction — 30 November 2026

The exact-head candidate `3965cc8` passed fresh Linux startup, source-archive creation and fresh archive installation, and browser QA. Its unit/API matrix failed three tests on Ubuntu, Windows, macOS and independent Python 3.11/3.13 runs ([push run 46370369305](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46370369305), [cross-platform run 46370369320](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46370369320), [PR run 46370376073](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46370376073)). The logs show two test doubles classifying the new structured map/reduce phase by obsolete prompt wording and returning the wrong response shape, plus one stale assertion requiring 2,048 tokens for intermediate map requests. Production intentionally uses 384 tokens for map/reduce and 2,048 for direct/final summaries.

The tests now identify phases from the actual response schema, verify stage-specific budgets and the 420-character output contract, and exercise eight bounded source notes through multiple reductions without losing any marker. An over-limit case at 421 characters is explicitly rejected. Local reproduction on the downloaded exact source archive first matched the failures; after correction, the focused summary, feature and robustness suites passed **82 tests**, with a further **33 summary evaluator/prompt/placeholder/memory tests** passing. Exact-head hosted verification remains required.

The dependent real-audio and Ollama jobs were skipped after the matrix failure. Browser QA and source archive installation are not substitutes for those jobs. The actual Qwen 3 4B summary corpus has not yet tested the new schema's `maxLength` enforcement or full six-case completion. Greek fluency, factual coverage and semantic review remain open; no acceptance gate is waived or closed. See [bounded summary evidence](summary-bounded-output-2026-11-30/README.md).


## Exact-head bounded-summary test correction and retained-output review — 30 November 2026

The 7dc284b candidate passed archive creation/installation, fresh Linux startup and browser QA, but its cross-platform unit/API matrix failed one stale assertion on Ubuntu, Windows, macOS and independent Python 3.11/3.13 runs ([push run 46396252637](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46396252637), [PR run 46396264740](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46396264740), [independent QA 46396252775](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46396252775)). The long-note test fixture was expanded from four to eight source segments so it genuinely exceeds the 3,200-byte reduction input after applying the 420-character per-note contract. Its chapter assertion still expected only four starts; production correctly returned all eight source starts. The assertion is corrected. Because the matrix failed, real audio and Ollama model jobs were skipped; no actual-model result is claimed for this candidate.

Manual review of the retained pre-boundary Qwen 3 4B summary artifact (run 46362631001, artifact 15352777531) found non-native Greek grammar in the bicycle-workshop case, a contradictory count phrase in the Greek quotation case, a verbose English consent restatement whose key points omit final actions, and first-plan bias in the long English board-game key points. The long Greek archive case did not complete final synthesis after the local Ollama endpoint disconnected. These are open summary-quality failures, not structural passes. The next real-model run must verify the 420-character schema enforcement and complete all six cases; the actual Greek text and later-decision fidelity require review. See [bounded-summary evidence](summary-bounded-output-2026-11-30/README.md).

## Greek personal-name collision guard — published; structural checks passed; model review pending

The retained dev-el-en-people-and-roles output in artifact 15352777531 shows Qwen 3 4B translating both distinct Greek names Ελένη and Έλενα as Elena, including assigning both people the same roles. The previous prefix guard correctly handled Ele / Elena but did not reject this full-name collision. A narrow guard now compares two distinct article-linked source forms against explicit full target forms and a reviewed Helen alternative for Ελένη; the existing shared-prefix guard runs first. Direct regressions replay the exact artifact and cross-segment form, and an API test verifies that a rejected translation remains a visible warning while the original Greek transcript persists and no bad translation is exported. Local translation tests (243), summary/feature/robustness tests (82), and summary evaluator/prompt/placeholder/memory tests (33) passed. This production change was published in `bb4bee3` as a direct child of `7dc284b`. Exact-head hosted structural verification passed: Ubuntu 1,139 tests + 54 subtests; Windows and macOS 1,133 + 54 each (six Linux-only process controls skipped); independent Python 3.11 and 3.13 each 1,139 + 54; browser QA 36/36; actual audio upload, fresh Linux startup and candidate archive installation passed. The independent Qwen 3 4B language/summary run was still running at the last PR update; its retained output remains unreviewed and the semantic quality gate remains open. It does not certify general entity recognition, roles or semantic translation. The English/Greek quality gate remains open. See [Greek name boundary evidence](translation-greek-name-boundaries-2026-11-30/README.md).


## Greek personal-name swaps and pronoun-safe handling — candidate follow-up

A source-derived replay of the published `bb4bee3` guard found that two distinct
names could be swapped across aligned translation segments while both full
forms remained present in the transcript, so the global presence check accepted
the wrong identities. The same check could reject a legitimate pronoun
replacement because one name was absent. The candidate now checks each aligned
source/result segment: a single-name source segment cannot be rendered as its
known peer name without its own form, while absence alone is allowed; segments
containing both names still reject a one-form collapse.

The exact helper replay reproduced the old swap acceptance and pronoun false
rejection. Seven local candidate cases passed their expected outcomes, and two
repository regressions were added. These are narrow structural checks, not
general semantic approval. Candidate branch:
`feature/linkscribe-name-role-swap-guard`, based on `bb4bee3`. Cross-platform
and browser hosted verification are pending before integration into PR #2.
The existing independent Qwen 3 4B run on `bb4bee3` remains a separate
unmodified run; its result must still be reviewed. No model, prompt, decoding,
provider rule, corpus, resource cap or acceptance threshold changed. No
translation or v1.0 gate is closed.


### Exact-source regex correction before hosted verification

Inspection of the candidate source caught doubled raw-string escapes in the
article-to-English-`the` check before hosted tests. The expression was
corrected to actual regex boundaries in `76e756e`. The existing
`The Nikos` regression is the direct check. Local replay after correction
rejects that case, accepts the neuter common-noun control, and retains the
expected outcomes for the seven swap/collision/pronoun/name cases. Hosted
cross-platform and browser verification remain pending; no gate is closed.


### Regression diagnostic alignment

The existing cross-segment collision test previously expected the old
transcript-wide `collapsed distinct Greek personal names` message. The
segment-aware implementation now reports the more precise
`changed the identity of a distinct Greek personal name` diagnostic for a
single-name segment translated as its peer. The test was renamed and its
expected diagnostic updated; the same-segment collapse test still expects the
original collapse diagnostic. No production acceptance condition was removed.


## Actual bounded-summary output review and map-stage instruction echo — 30 November 2026

The exact `bb4bee3` independent QA run [46397254514](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46397254514) completed, with structural/install/real-audio jobs passing and real Ollama failing. The downloaded [artifact 15371410106](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46397254514/artifacts/15371410106) ZIP matched the log SHA-256 `ddd172f7f36dc3ffd88fa27cd1adf4597643b30e57ad28db76cb39d4719ed38a`. Translation: 6 automatic passes, 2 review flags, 4 errors (duration, name collision, numeric values twice); none is semantic approval. Summary corpus finished all six evaluations, five structural passes and one failure. Actual English long-form map notes repeated the system instructions in all three map calls; final synthesis invented generic project/timeline/stakeholder claims absent from the board-game transcript despite passing structural checks. Greek long-form map repeated English instructions in the first four calls, then hit the 384-token cap on the fifth (355.179 seconds total); the original transcript persisted and no summary was saved. The Greek short outputs also still show fluency and contradictory-count problems. This is not a quality pass or a reason to increase the resource cap.

The separate name-role swap candidate `e1bb055` was 12 commits ahead of `bb4bee3` with no divergence. Its [cross-platform matrix](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46410294486) and [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46410294420) passed. Once the earlier model run was complete, an expected-head non-force fast-forward integrated the tested candidate into PR #2's branch; no prior history or master changed.

This review candidate separates intermediate map/reduce factual-note instructions from final-summary/key-point formatting. It also rejects the two actual recurring instruction-echo lead-ins in combination with instruction vocabulary (quantities and permission limits), before bogus notes can reach final synthesis. Quoted task words inside a genuine statement remain allowed. Direct/final prompts, response schemas, input/output/token caps, timeout, default model, model access, source corpus, and acceptance thresholds are unchanged. Local tests on the SHA-verified bb4bee3 source archive with these summary-only edits passed 61 summary tests and 59 feature/robustness tests, including exact replay of the English and Greek instruction echoes. The summary source is unchanged between bb4bee3 and e1bb055 before these edits. This proves only targeted regression behavior; new actual-model inference on the review candidate remains required, especially long Greek fluency and English final-decision fidelity. No v1.0 gate is closed. Candidate is isolated on a review branch to avoid interrupting or duplicating current PR workflows.

## Cross-field summary instruction echo validation — 30 November 2026

The integrated `8b7ea93` PR matrix [46426823583](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46426823583) completed successfully on Ubuntu, macOS and Windows. This is structural verification; no new model result is inferred. The earlier real-model artifact documented above contained both final-summary and map-stage instruction echoes. Source review showed the guards only protected the field where each pattern was originally observed. A synthetic replay moving those known patterns between notes, chapter titles, summaries and key points reproduced 12 false acceptances in a 21-case local extracted-helper harness (9 passed). The candidate shares the existing narrow recognizers across all four fields, before chapter-title truncation. All 21 controls passed after the correction, including quoted task words, factual Greek/English, original bounds and duplicate-key-point rejection. The shortened map patterns in the cross-field controls are synthetic derivatives of observed lead-ins, not newly observed actual model outputs. Direct git access failed DNS in the local container, so verification is limited to extracted source helpers and not a complete application test. The regression module is retained for full suite verification. No prompt, model, input/output limits, source corpus, provider rules or acceptance threshold changed. The candidate is isolated from the development branch to avoid interrupting unseen push-triggered jobs. No language-quality or release gate is closed.


## Exact-head model review and bounded closing-source correction — 30 November 2026

The integrated 8b7ea93 independent QA [46426808522](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46426808522) failed. SHA-verified artifact 15384653341 shows 6 automatic translation passes, 2 review flags and 4 errors; summary 5 structural passes and one failure. The revised English long-form map no longer echoes instructions, but all three notes fill the 420-character limit and the final synthesis omits the confirmed later plan while retaining the provisional one. Greek long-form stops on its first map at the unchanged 384-token limit. The earlier guard candidates were recovered from exact blob-matched source; the existing emoji-only nonshrinking regression fixture was corrected to reach the intended reducer while preserving its limits and call-count checks. A closing-source split adds at most one bounded map at an authentic source boundary; the retained English case now gives the last three segments an independent 1,328-byte request. Greek's existing seven maps are unchanged. Soft intermediate note targets (220 characters Greek, 300 otherwise) leave token headroom and prioritize later decisions; all hard limits, original corpora and semantic acceptance criteria remain unchanged. Local 487 targeted tests and 26 robustness/privacy tests passed; two separate audio decoder checks were blocked by missing PyAV. Exact new hosted and model QA required; no v1.0 gate closed. See [retained model review and exact-source verification](summary-closing-coverage-2026-11-30/README.md).


## Greek intermediate generation-length recovery — 30 November 2026

Exact-head 1d4e9b5 [independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46461630742) failed real Ollama; platform/API, installation and real audio checks passed. Verified artifact 15399073518 shows English closing-plan values correctly represented, but incomplete notes and planned-versus-completed ambiguity remain. Translation 6 automatic passes, 2 review flags, 4 errors; summary five structural passes and one failure. Greek long-form first map exhausted all 384 tokens with incomplete JSON despite soft target. Candidate permits a single Greek intermediate retry with a 220-character note and 60-character chapter schema, then keeps that mode; all token/request/timeout limits, model, original corpus and quality gates unchanged. Raw failure retained, no truncation or repeated retries; QA checks exact retry provenance. 128 targeted local regressions passed, not new real-model results. Actual semantic coverage and latency tradeoff remain open. See [retained evidence](greek-summary-length-recovery-2026-11-30/README.md).


## Verbatim closing evidence in final synthesis — 30 November 2026

The actual retained Qwen 3 4B artifact at `1d4e9b5` (15399073518, SHA-256 `9de26e64471295a69e39ef63f578b608839d51bb25f5f8dc5f1c35589c09a627`) confirms that the improved long English board-game summary contains the correct final venue/date/capacity but says the planned event was already organized. The last source map explicitly contains the fact that the event has not been held, and the final note omitted that qualification. The new candidate preserves the entire existing synthesis note input and, only when it fits the unchanged 3,200-byte user-input cap, appends the exact timestamped and speaker-labelled closing excerpt. No extra inference or reduction is requested; short transcripts and the no-room path retain their original prompts. A real-output offline replay increases synthesis input from 1,687 to 3,055 bytes, restores the exact event-not-held and future-task statements, and retains the same five inference requests. The evaluator now independently checks all reduction and synthesis inputs against observed notes and checks each source fragment's speaker annotation against the original segment. Local selected tests: **466 passed**, including nine new controls and combined Greek length recovery. Actual new model inference is still required; more input may increase prompt-evaluation time and could affect semantic quality. No model, source corpus, resource cap or acceptance requirement changed. See [retained artifact replay](summary-closing-source-replay-2026-11-30/README.md).


## Numeric and reference-code preservation and full structural summary execution — 30 November 2026

Exact-head e760770 [Independent QA 46484883172](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46484883172) completed all six summary cases structurally; the long English summary now preserves the event-not-held qualification. The long Greek summary completed but remains materially incomplete and contains two literal "string" chapter titles. Translation remains 6 automatic passes, 2 review flags, 4 errors; actual corrupted amount and identifier outputs recur. All exact-head platform, browser, installation and real upload jobs passed. The new production candidate adds conditional locale-aware numeric/reference-code prompt guidance and a narrow per-segment opaque-code preservation guard without altering prior numeric checks or inference caps. On the exact source archive 579 selected tests passed, including 14 new controls, and replay of all 12 retained actual translation cases preserved source requests, request counts and previous acceptance/rejection. Actual new inference, semantic review and remaining release requirements stay open. See [retained evidence](translation-reference-code-guidance-2026-11-30/README.md).


## Greek summary schema echo and compact note cutoff — 30 November 2026

Exact-head d3222eb independent QA [46494986255](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46494986255) failed real Ollama; platform, browser, installation and real upload jobs passed. Actual SHA-verified artifact 15419820621 remains 6 translation automatic passes, 2 review flags and 4 errors; six structural summary passes include two Greek maps returning only schema labels and five 220-character compact notes cut mid-sentence. New candidate adds narrow source-aware schema echo rejection, conservative compact cap cutoff rejection and a lower Greek soft character target (150) with complete-sentence guidance. 594 selected tests pass; seven actual bad notes rejected in offline replay. The stricter guard may produce a visible summary failure rather than a false success, and shorter notes may lose facts. New real-model inference and semantic review are required; all existing caps, corpora and release gates remain. [Evidence](summary-schema-echo-2026-11-30/README.md).


## Native Greek intermediate summary instructions — 30 November 2026

Exact-head 7465396 [independent QA 46504880514](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46504880514) failed actual Ollama; platform, browser, installation and real upload jobs passed. SHA-verified artifact 15422711390 records seven translation automatic passes, one review flag and four errors; five structural summary passes and one failure. The Greek long-form map exhausted 384 tokens; the compact retry stopped at 233 tokens with exactly 220 note characters ending mid-word. Existing rejection preserved the source rather than saving a false summary. Candidate switches Greek intermediate map/reduce prompts to native Greek with soft one/two-sentence guidance and unchanged hard limits, source chunks, retry budget, model and evaluator. 595 selected tests passed against recovered exact source plus edits; changed Python blob hashes match the locally tested bytes. New inference is needed, including fidelity and latency; no quality or v1.0 gate closed. [Evidence](summary-native-greek-intermediate-2026-11-30/README.md).


## Greek long-map workload repacking — 1 December 2026

Exact-head b341c35 [independent QA 46516434259](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46516434259) failed real Ollama; other workflows and actual upload passed. SHA-verified artifact 15427596294 records 6 translation automatic passes, 2 review flags, 4 errors and 5/6 structural summary passes. Native Greek map instructions did not resolve long-form generation: map 1 hit 384 tokens; the compact retry repeated the same opening, cut off at 220 characters. A short Greek summary also merely repeated its chapter title. New candidate repacks existing long Greek source parts targeting 2,200 bytes; actual retained first map shrinks from 2,412 to 1,597 bytes, with 7 maps becoming 11 and no changed source parts, while the other five corpus cases are unchanged. Hard input/output/token limits, retry budget, model, corpora and gates unchanged. 602 selected local tests passed; all seven changed Python blobs match tested bytes. More calls may increase total time; actual model fidelity and resource verification remain open. [Evidence](greek-summary-map-repacking-2026-12-01/README.md).


## Alternate Greek compact retry and direct-title separation — 1 December 2026

Exact-head 9cf137a [independent QA 46526070261](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46526070261) failed actual Ollama; cross-platform, browser, installation and real upload passed. SHA-verified artifact 15430039200 records six translation automatic passes, two review flags, four errors and 5/6 structural summary passes. Smaller Greek source maps still copied the opening: first attempt hit 384 tokens, retry ended at 220 note characters mid-word. The direct Greek quotation/correction summary again equalled its chapter heading. New candidate uses an alternate concise native-Greek compact task after the existing length failure, with independently verified exact prompt/source/schema contract; same token cap and one extra request. The direct path distinguishes factual summary from heading and rejects title-only output for substantial sources, preserving short-source and missing-title behavior. Replay of four actual direct outputs rejects the observed defective one and accepts the other three; retained failed long responses still fail. Exact-source local tests: 609 passed, all four Python blob hashes matched. Actual new inference and semantic/resource review required; no release gate closed. [Evidence](greek-summary-alternate-retry-2026-12-01/README.md).


## Bounded translation-copy recovery — 1 December 2026

Exact-head 6000513 [Independent QA 46535286371](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46535286371) failed actual Ollama; cross-platform, browser, installation and real upload passed. SHA-verified artifact 15433624963: 6 translation automatic passes, 2 review flags, 4 errors; summary 5/6 structural passes. The previously title-only Greek direct case now gives a substantive factual paragraph; long Greek remains incomplete, with a generic task-description note then a rejected truncated compact note. Actual English-to-Greek amount case returned both source strings unchanged. Generic JSON translation now uses at most one alternate target-language inference per phase, only for an entirely copied source-language prose batch, with identical source/schema/model/options and all prior guards. Prior successful batches are not replayed. Offline inspection of 20 actual replies triggers only the observed copied batch. 12 new controls and 621 selected local tests pass. Broader local diagnostics are not green due to missing audio/provider dependencies and one import-isolation assertion; full hosted and new actual-model verification remain necessary. One bounded extra request can increase latency; semantic fidelity is unproven. No release gate or advertised requirement weakened. [Evidence](translation-copy-recovery-2026-12-01/README.md).


## Repetition-aware bounded translation recovery — 1 December 2026

Exact-head f6da672 [independent QA 46544624334](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46544624334) failed actual Ollama; cross-platform, browser, installation and real upload passed. SHA-verified artifact 15439014947: 6 translation automatic passes, 2 review flags, 4 errors and 5/6 structural summary passes. The previous copy retry executed but returned incomplete English and was correctly rejected by numeric validation; long Greek map remains incomplete. An accepted quoted-instruction translation repeated an eleven-word passage not repeated in the source. Candidate detects a narrow nearly adjacent ten-token repetition with conservative source-repetition exemption, shares the existing single retry with copied batches, and rejects persistent or reassembled unsupported duplication without changing source. Offline replay of all 21 actual replies flagged only the observed loop; 9 focused and 578 selected exact-source tests pass. The alternate reply is synthetic; actual model recovery, semantic accuracy and resource/latency effects remain open. No model, source corpus, resource cap, provider restriction or acceptance requirement changed. [Evidence](translation-repetition-recovery-2026-12-01/README.md).

## Reference-code recovery within the shared retry budget — 1 December 2026

Exact-head 50ac220 [independent QA 46552503416](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46552503416) failed actual Ollama; cross-platform, browser, installation and real upload passed. SHA-verified artifact 15442418808: six automatic translation passes, two review flags, four errors and 5/6 structural summary passes. Repetition recovery removed the observed loop in actual inference, but its alternate quoted-instruction output still mistranslates reading aloud and is incomplete. Long Greek-to-English again corrupts B-19 to B-1:9 and has independent meaning errors. Candidate adds a bounded exact-code-by-input-ID hint on a mismatching batch, using the existing single retry shared with copy/repetition; final guards, source/schema/model/options, input and generation caps, provider restrictions and release requirements unchanged. Local 587 selected tests pass, including nine new controls. Offline replay of 22 actual replies flags only the observed code corruption; replay of the actual six requests plus a synthetic corrected final reply passes structural guards without replaying earlier batches. Actual model recovery and semantic/resource review remain open; no v1.0 gate closed. [Evidence](translation-reference-recovery-2026-12-01/README.md).

## Backup source-time alignment and roundtrip verification — 1 December 2026

Exact-head 9f4c95d [Independent QA 46561232429](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46561232429) failed actual Ollama; platform, browser, installation and real upload passed. Verified artifact 15447771485 records six automatic translation passes, two review flags, four errors and 5/6 structural summary passes. Actual reference-code recovery still corrupts B-19; long Greek summary remains incomplete. Independent backup review reproduced seven classes of source-relative timestamp/count corruption accepted by legacy/current ZIP validation. Shared validation now enforces exact translation segment count and paired times and actual source chapter starts during restore and streamed export; invalid existing data produces explicit HTTP 409 without editing or dropping records. Valid v1/v2 archives and legacy speaker fields preserved; raw local recovery procedure documented. 18 new controls, 105 selected tests passed; offline SQLite/ZIP roundtrip of 14 actual retained model-output/source records preserved all exact saved fields. Missing faster_whisper blocks one additional local speaker test. New hosted and language-quality verification remain open; no acceptance requirement changed. [Evidence](backup-temporal-alignment-2026-12-01/README.md).


## Strict lossless browser backup export — 1 December 2026

Exact-head c069b80 platform, browser and candidate installation passed. Live-source QA 46569123757 failed both jobs; SHA-verified artifact 15450365361 shows Dailymotion acquisition/ordinary integration, silence, white noise and restart passed, but unchanged late-dialogue recognition check failed one of four anchors (510–529s world-changed). YouTube/Vimeo acquisition remains blocked in this run. Separate backup review reproduced twelve cases of HTTP 500, un-restorable or lossy successful export, including silent removal of damaged highlights by the interactive recovery view. Export now strictly decodes raw SQLite JSON and shares full restore validation; explicit HTTP 409 preserves all stored data. 96 selected tests passed, including 12 new negative cases and valid highlight roundtrip. Actual hosted database copy: both records restored with every saved field and repeat ZIP bytes identical. Exact-new-head hosted and semantic/resource verification remain open; no release gate weakened. [Evidence](backup-strict-export-2026-12-01/README.md).


## Non-destructive title edits — 1 December 2026

Exact-head 59bffac platform, browser and installation passed; Independent QA 46574847166 failed. Verified artifact 15454280447: six automatic translation passes, two review flags, four errors, and four of six structural summary passes. A title-only library edit previously erased all generated enhancements and changed untouched multiline text. Candidate now preserves exact stored source and derived work on title-only saves; actual source edits still invalidate stale output. Transactional revision protection and batch title updates remain. Four new regressions and 154 selected tests pass, including actual API exports and ZIP contents. Python/JS syntax passes. Expanded hosted browser scenario requires verification; local Chromium policy blocked loopback navigation. [Evidence](library-title-only-edit-2026-12-01/README.md). No release gate weakened.


## Restored-library editing compatibility — 1 December 2026

Exact-head ffa401e platform, browser, installation, independent Python suites and actual upload passed; actual Ollama and both live-source jobs failed. Direct log 142420258014 reports 6 translation automatic passes, 2 review flags and 4 errors; direct log 142419788546 reports both late-dialogue checks failed. Valid restored records could not be renamed or edited if untouched fields exceeded new-input limits. Candidate checks changed fields only, preserving existing stored values and keeping all new-input limits and revision protections. Actual SQLite/ZIP/API regressions: 7/7 new controls, 103 selected tests passed; the new real-browser scenario is pending. No new quality or release gate closed. [Evidence](restored-library-edit-2026-12-01/README.md).

## Browser editor validation regression — 1 December 2026

Exact-head 78c8727 [browser QA 46589585720](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46589585720) failed 4/37 scenarios (33 passed), including the ordinary blank-title message and three dependent fixture searches; restored-legacy editing itself passed. Restore changed-field-only immediate blank validation with exact saved-source snapshot and refresh after accepted opens/highlights/saves, including concurrent newer edits. Exact source JavaScript handler replay (simulated DOM/API) 9/9 passes versus 2/9 at parent, full inline script parses; existing browser checks retained and restored scenario expanded. Exact-head real-browser execution remains required. No gate weakened. [Evidence](browser-editor-validation-2026-12-01/README.md).


## Near-copy translation recovery — 1 December 2026

Exact-head ba789cf browser, platform, candidate installation and actual upload passed; [independent QA 46598129400](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46598129400) failed. SHA-verified artifact 15464636119 shows 6 automatic translation passes, 2 review flags, 4 errors and 4/6 structural summary passes. A long English-to-Greek response retained 121/122 aligned letter runs while corrupting a quantity and word, escaping exact-copy recovery. Candidate detects narrow near-copy prose using source-script and aligned-run thresholds, shares the existing single recovery request, and rejects persistent or reassembled near-copies. Offline replay flagged only the observed reply of 21; 14 new controls and 580 selected tests passed. Actual recovery and semantic/resource verification remain open; no acceptance requirement weakened. [Evidence](translation-near-copy-2026-12-01/README.md).


## Reversible protected-reference recovery — 1 December 2026

Exact-head cbd52a0 platform/browser/candidate installation/actual upload passed. [Independent QA 46606298470](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46606298470) cancelled at its 35-minute job limit; verified artifact 15468251784 contains 6 translation automatic passes, 2 review flags, 4 errors and 3/6 structural summary passes with an incomplete final report. Both Greek direct summaries timed out; long Greek disconnected during cancellation, not proven OOM. Actual reference retry still corrupted B-19. New candidate replaces opaque codes with unique reversible per-entry markers only during the existing single recovery, checks exact marker counts and membership, restores ledger values then retains all final guards. Input cap, original source, model, inference budget, provider policy and acceptance gates unchanged; unsafe masking falls back to original hint. 590 selected local tests passed; offline replay of six actual original requests/replies and one synthetic protected retry preserved request count and source metadata. Actual new inference, semantic and resource verification remain open. [Evidence](translation-protected-reference-2026-12-01/README.md).


## Source-excerpt constrained Greek compact recovery — 1 December 2026

Exact-head 3cccabb platform, browser, candidate installation and real upload passed; [independent QA 46615709352](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46615709352) failed. Verified artifact 15470604683 records six translation automatic passes, three review flags, three errors and five of six structural summary passes. Actual reversible reference recovery preserved B-19 in the completed long Greek-to-English result, but Eleni/Thursday review flags and semantic defects remain. Long Greek map exhausted 384 tokens, then accepted a generic task heading before stopping on a truncated second compact note. New candidate constrains eligible Greek compact map notes to exact verbatim source excerpts using a bounded enum, preserving original speaker/time, full user source message, single retry, note/title/generation caps and final synthesis. Independently reconstructed schema/membership and all existing coverage checks remain; split or ineligible source uses existing fallback. 614 selected tests passed including 12 new controls. All 11 exposed long Greek maps eligible; actual first request and failure replayed, subsequent replies synthetic. Choice relevance, missing facts, actual grammar support, latency, resource fit and meaning remain unverified. No release gate weakened. [Evidence](greek-summary-extractive-recovery-2026-12-01/README.md).


## Independent language-QA deadlines and Windows UTF-8 correction — 1 December 2026

Exact-head 44c0ecc Windows push/PR matrices failed six new Greek recovery tests because a fixture was implicitly decoded using CP1252; Ubuntu/macOS/browser/candidate installation/independent Python/fresh Linux/actual upload passed. [Independent QA 46626735418](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46626735418) cancelled at 35 minutes. SHA-verified artifact 15479911208: seven automatic translation passes, two review flags, three errors; five structural summary passes and one failed long Greek (incomplete report). Three actual compact enum responses selected exact source members, but the next call disconnected at cancellation; relevance/meaning and memory cause are unapproved. Explicit UTF-8 fixture read restores Windows compatibility. Split the existing real model job into two required non-fail-fast matrix jobs with distinct artifacts and the same per-job 35-minute cap; full bilingual smoke runs once and both unchanged full corpora run once. No inference or product resource limits, model, source or release requirements changed; aggregate runner cost may rise due to separate setup and actual completion. 564 selected local tests passed, including CP1252 reproduction and actual Bash dispatch/exit-code controls. New hosted and semantic/resource verification required. [Evidence](language-qa-deadline-isolation-2026-12-01/README.md).


## Protected Greek distinct-name recovery — 1 December 2026

Exact-head fb300687 Windows, Ubuntu, macOS, browser, installation, independent Python and real audio upload passed. Separate [language QA 46636083837](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46636083837) completed both corpora; summary job passed all six structural checks including long Greek (610.729 s, 13 inferences), but semantic review identifies missing consent, count and payment qualifications. Translation failed with six automatic passes, three review flags and three errors; actual distinct-name collapse recurred. New candidate reversibly protects a narrow article-marked same-entry pair of source-derived Greek names during the existing single retry, rejecting invalid or extraneous markers and names and retaining all final guards. Offline screening of 23 actual replies triggers only the observed collapse; 12 new tests and 593 selected local tests passed. Actual recovery and semantic/resource review remain open; no acceptance requirement changed. [Evidence](translation-protected-names-2026-12-01/README.md).


## Protected-name recovery diagnostic regression — 1 December 2026

Exact-head 05a619f push/PR platform matrices failed the existing distinct-Greek-name API warning test; independent API suites failed and real upload/Ollama jobs were skipped. Browser, fresh Linux and candidate archive installation passed. The protected-name retry concealed the original identity defect behind its marker error. Candidate retains both diagnostic causes in durable job/library warnings without changing inference, validation or resource limits. Exact-source local replay: 1 failed/12 passed before, 16 passed after; 437 feature/API and translation/Marian tests passed. Full local suite not green (missing provider/audio packages and import-isolation failure); exact-head hosted verification and actual model quality remain open. No gate weakened. [Evidence](translation-name-recovery-diagnostics-2026-12-01/README.md).

## Bounded elapsed-duration translation recovery — 1 December 2026

Exact-head 197ff600 platform/browser/candidate installation/actual upload passed; [independent QA 46655130959](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46655130959) translation failed (7 automatic passes, 2 review flags, 3 errors), summary 6/6 structural passes (long Greek 616.056 s). Verified translation artifact 15493926271 exposed a repeated elapsed-duration inversion, rejected without recovery. Candidate adds whole-entry inversion detection to the existing shared single retry, requiring the original explicit elapsed quantity/unit relation in the retry plus all existing final guards. Actual first reply replayed, corrected response synthetic; screening 23 actual parseable replies triggered only the observed failure. 13 focused and 464 selected local tests passed. Actual semantic/latency/resource verification remains open; no acceptance requirement weakened. [Evidence](translation-duration-recovery-2026-12-01/README.md).

## Truncated source-copy recovery guard — 1 December 2026

Exact-head ad1df213 platform/browser/candidate installation/actual upload passed; [independent QA 46665796588](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46665796588) translation failed (7 automatic passes, 4 review flags, 1 error), summary 5/6 structural passes (long Greek timed out during final synthesis, 1035.45 s). Verified translation artifact 15501020533 revealed a 59-of-122-letter-run exact prefix copy on the recovery attempt that escaped equal-length near-copy validation. Candidate detects long exact source-script prefix/suffix copies under the same bounded single retry; exact full actual-response replay stops after 2 instead of 5 inferences, avoiding the three later calls that took 374.037 s in the recorded run. 24 focused and 474 selected local tests passed; screening 24 parseable actual replies found only the observed new trigger. Actual new inference, semantic and resource verification remain open; no acceptance requirement weakened. [Evidence](translation-truncated-copy-2026-12-01/README.md).


## Protected Greek copular-subject recovery — 1 December 2026

Exact-head 45f3f687 platform/browser/candidate installation/actual upload passed; [independent QA 46677729313](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46677729313) failed both actual model jobs. Verified artifacts 15504333051 and 15507781433 record seven automatic translation passes, three review flags, two errors, and three of six structural summary passes. Both direct Greek summaries and final long Greek synthesis exceeded the 240-second per-request limit. Actual name recovery preserved markers but incorrectly added English 'the' to a protected subject; existing guard rejected it. New candidate includes the singular nominative article in the protected marker only for an entry-initial name followed immediately by an explicit Greek copula, retaining all other case and preposition cues and final guards. 21 focused and 507 selected local tests passed. Actual bad reply still fails; synthetic corrected reply passes offline with source and metadata preserved. Actual model compliance, semantic and resource review remain open; no acceptance requirement weakened. [Evidence](greek-protected-subject-2026-12-01/README.md).


## Reversible financial amount copy recovery — 1 December 2026

Exact-head 5689a684 platform/browser/candidate installation/actual upload passed; [independent QA 46690329327](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46690329327) translation failed (7 automatic passes, 4 review flags, 1 error), summary 6/6 structural passes (long Greek 586.038 s). Actual Greek subject recovery preserved distinct names and correct article handling; Nikos/Nick remains flagged. Verified artifact 15513320799 shows the remaining hard error: copied Bitcoin-amount source then split its first entry across two output entries. Candidate uses a reversible, bounded financial-amount ledger only for the existing exact-copy retry; per-entry unique ordered markers and target-locale restoration preserve numeric values and explicit units, with unchanged final guards and retry/size/time limits. 527 selected tests passed; actual failed response replayed and successful retry synthetic. Actual model compliance, semantic and resource review remain open; no acceptance requirement weakened. [Evidence](translation-protected-amounts-2026-12-01/README.md).


### 2026-12-01 — Greek summary quote context and native synthesis

See [checkpoint evidence](greek-summary-context-2026-12-01/README.md). Parent actual language QA failed (7/12 automatic translation passes, 4 reviews, 1 error; 5/6 structural summaries; long Greek final inference timeout). The quote-bearing compact map now receives full source rather than an isolated sentence enum; hierarchical Greek synthesis uses native instructions. 665 selected local tests passed; offline replay uses two synthetic responses for changed requests, not new model inference. Release gates and resource limits unchanged; no release approval.


## Damaged batch archive item isolation — 1 December 2026

Exact-head fbbb921 platform/browser/candidate installation/actual upload passed; [independent QA 46719716866](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46719716866) failed both model jobs. Verified artifacts 15529535835 and 15528896215: 8 automatic translation passes, 3 reviews, 1 HTTP 500 during protected amount recovery; 3/6 structural summaries, two short Greek request timeouts and long Greek compact-note truncation rejection (560.059 s). No semantic approval. Separate batch defect reproduced: one unreadable saved record caused the entire ZIP endpoint to fail (8/8 new cases). Candidate reports the failed item explicitly and retains healthy exports, all raw data and journal entries. 106 selected tests on exact parent source plus candidate changes passed, including eight new HTTP/SQLite/ZIP regressions. Local verification resolves this narrow defect; no redundant hosted AI run triggered by this checkpoint. Exact-head hosted and remaining release verification still required. [Evidence](batch-archive-damaged-record-2026-12-01/README.md).


## Saved batch warning isolation — 1 December 2026

Exact parent 7a49f5f had no returned PR workflow runs; previous fbbb921 actual language failures remain open. A damaged processing_metadata value could break both saved batch history readers through their shared warning query. Candidate isolates malformed JSON/Unicode/shape per record, preserves valid warnings and raw data, and retains unexpected SQL failures. Local exact-function SQLite replay: 9 failed/4 passed before, 13 passed after; direct checkout unavailable due to DNS. Full HTTP/browser and hosted verification not run. No language or release gate closed. [Evidence](batch-warning-damage-2026-12-01/README.md).

## Damaged optional highlights read isolation — 1 December 2026

A real SQLite record with malformed optional highlights TEXT or deeply nested JSON could not be opened despite intact original transcript and other enhancements. Candidate decodes optional highlights separately and uses the existing explicit warning/recreate path, without rewriting raw data or relaxing source binding or strict backup validation. Exact relevant function replay with real SQLite and original validator: 2 failed/11 passed before, 13 passed after; direct checkout blocked by DNS. Full HTTP/browser and hosted tests remain outstanding, as do all previous semantic, provider and resource release blockers. [Evidence](highlight-read-damage-2026-12-01/README.md).

## Batch archive optional-highlight read parity — 2 December 2026

The prior individual-record highlight recovery missed the batch ZIP snapshot's separate SELECT * reader. Invalid UTF-8 optional highlight TEXT caused SQLite decoding failure and blocked the entire archive. Shared safe projection retains the existing WAL connection and strict mandatory/backup behavior. Exact-function local SQLite and actual ZIP replay: 3 failed/9 passed before, 12 passed after; both transcripts and their healthy enhancements export with a specific warning for omitted damaged highlights. Direct checkout still blocked by DNS; full HTTP/browser/hosted and language/provider/resource verification remain open. No release gate weakened. [Evidence](batch-highlight-read-parity-2026-12-02/README.md).


## Optional processing provenance read isolation — 2 December 2026

Real SQLite optional metadata damage could make intact transcript records unreadable or unsafe to serialize in ordinary and batch reads. Shared projection and a validated read-only recovery view preserve readable warnings and core content with explicit notice; raw backup, edit and write validation remain unchanged. Local exact-function SQLite replay: 11 failed/5 passed before, 16 passed after; UTF-8/UTF-16 and raw data/journal preservation verified. Direct checkout blocked by DNS; full HTTP/browser/hosted and prior semantic/provider/resource verification remain open. No release gate weakened. [Evidence](processing-metadata-read-damage-2026-12-02/README.md).

## Non-destructive editing with damaged provenance — 2 December 2026

Invalid UTF-8 optional metadata caused title-only saves to fail; source changes with malformed metadata could raise uncaught exceptions. Candidate avoids decoding optional provenance on title-only edits and validates raw metadata for real source changes, returning existing edit conflict without mutating raw data. Exact-function SQLite replay: 6 failed/3 passed before, 9 passed after. Raw derived fields and batch journal preserved; healthy edits in UTF-8/UTF-16 verified. Direct checkout still blocked by DNS; full HTTP/browser/hosted and prior semantic/provider/resource gates remain open. No acceptance requirement weakened. [Evidence](metadata-edit-damage-2026-12-02/README.md).


## Bounded batch warning recovery — 2 December 2026

Saved batch history bypassed existing processing-provenance size and nested-object validation. Candidate enforces existing warning and provenance bounds while preserving legacy filtering, valid independent warnings and raw SQLite rows. Exact-function SQLite replay: 7 failed/3 passed before; 23 passed after including 13 unchanged regressions. Direct checkout still blocked by DNS; full HTTP/browser/hosted verification and all outstanding release gates remain open. No acceptance gate weakened. [Evidence](batch-warning-bounds-2026-12-02/README.md).


## Cross-platform batch export contract regression — 2 December 2026

Exact parent ae9e184 [LinkScribe tests 46786635674](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46786635674) failed on all three platforms: two obsolete assertions required discarding items with malformed optional provenance after the new explicit recovery behavior. Retained all six mandatory-JSON failure cases; eight replacement optional recovery controls require complete original and derived exports, explicit warnings, unchanged healthy records and byte-identical unaffected ZIP members, raw rows and journal. Local actual HTTP/SQLite/ZIP extracted-source replay: 2 failed/9 passed before, 17 passed after; warning and export suppression negative controls fail as expected. Direct checkout still blocked by DNS; full exact-head hosted/browser verification remains outstanding. No production code or gate weakened. [Evidence](batch-export-contract-regression-2026-12-02/README.md).

## Damaged batch options — 2 December 2026

Exact parent `624a793` [unit/API workflow 46795401189](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46795401189) completed successfully on Ubuntu, Windows and macOS. A separate local SQLite reproduction found malformed saved batch options can abort all pending-batch discovery and history/archive reads before per-batch recovery runs. Candidate isolates malformed JSON, non-object settings and undecodable TEXT as an explicit null sentinel, never substituting default processing settings. Other batch snapshots and raw journal rows remain intact. Startup rejects the damaged settings; status and ZIP report surface a warning. Local exact batch-store module plus extracted library connection/transaction functions: 15 failed/3 passed before; 22 passed after including four unchanged snapshot tests. Full app startup, HTTP/ZIP warning and hosted candidate verification remain outstanding. No gate changed. [Evidence](batch-options-damage-2026-12-02/README.md).


## Failed batch archive recovery — 2 December 2026

Terminal error batches now expose available transcript exports and the batch report, including explicitly identified saved-before-acknowledgement records. Active batches remain unavailable for ZIP and raw journal/library state remains unchanged. The local HTTP/SQLite adapter harness passed four cases; full repository and browser verification remain pending. See [evidence](failed-batch-archive-2026-12-02/README.md). No release gate is closed.

## Saved-record failure isolation during batch resume — 2 December 2026

Exact parent `c15384a` cross-platform tests, browser, candidate installation and actual upload passed. Actual [independent QA 46809481644](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46809481644) failed both model jobs (8 translation automatic passes, 3 reviews, 1 error; 5/6 structural summary passes); [live-source QA 46809481576](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46809481576) failed both jobs. The interrupted batch worker could abandon later work on an unreadable saved record, or resurrect an already-terminal error. Candidate isolates known decode/basic shape failures, retains raw data and explicit failure, and continues subsequent items without retrying the damaged record; unexpected database failures still propagate. Local exact-worker SQLite adapter replay: 17 failed/2 passed before; 19 passed after. Full repository/startup/browser and remaining release verification are pending. No gate changed. [Evidence](batch-saved-record-recovery-2026-12-02/README.md).


## Restart journal admission parity — 2 December 2026

Exact parent `1fb9f7e` [PR matrix 46817015308](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46817015308) passed on Ubuntu, Windows and macOS. Local reproduction found recovery accepted nonboolean speaker/summary flags, empty/oversized/duplicate batches and malformed work-directory IDs; the last could remove an unrelated temporary input file during cleanup. Candidate applies existing admission bounds, canonical source identity and ID checks before filesystem operations; original options/children remain unchanged and healthy batches continue. Local exact-function SQLite/filesystem adapter replay: 10 failed/1 passed before; 11 passed after. Full repository integration, browser and outstanding language/provider/resource verification remain pending. No gate changed. [Evidence](batch-resume-validation-2026-12-02/README.md).


## Batch archive decode and render isolation — 2 December 2026

Exact parent `a35b75d` [PR matrix 46824304809](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46824304809) passed on Ubuntu, Windows and macOS. Invalid mandatory SQLite TEXT or parseable malformed transcript/enhancement data could abort all batch exports. Candidate isolates known decode/render errors before writing any item members, preserves healthy ZIP contents and raw rows, and propagates unrelated database/disk failures. Local exact-function SQLite/ZIP adapter replay: 20 failed/2 passed before; 22 passed after. Full repository integration and outstanding language/provider/resource verification remain pending. No gate changed. [Evidence](batch-archive-render-damage-2026-12-02/README.md).

## Caption admission and regional track selection — 2 December 2026

Exact parent `712408e` [PR matrix 46832849167](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46832849167) passed on Ubuntu, Windows and macOS. Caption admission accepted nonfinite/negative/out-of-limit timing, malformed text and non-restorable segment sizes; entity-only blank tracks could block an otherwise eligible track, and regional English/Greek tracks lost auto preference. Candidate validates nonblank cues against existing recording/backup limits, retains order and language, tries another eligible listed track only after successful empty fetch, and leaves access failures and existing link mode fallback unchanged. Exact-function local provider/worker adapter replay: 21 failed/2 passed before; 23 passed after. No live provider calls or full integration verification; semantic, provider and resource release gates remain open. No gate changed. [Evidence](caption-admission-2026-12-02/README.md).

## Speech recognition output admission — 2 December 2026

Exact parent `25774bc` [PR matrix 46841058739](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46841058739) completed successfully. ASR admission now enforces existing restorable nonblank text, segment count and language bounds before optional timing or saving, with readable errors for malformed output. Exact-function local mocked decoder/model replay: 11 failed/3 passed before; 14 passed after. No real inference, full app or resource verification of the candidate. No gate changed. [Evidence](asr-admission-2026-12-02/README.md).


## Restorable translation assembly bounds — 2 December 2026

Exact parent `eda36f1` [platform workflow 46849396958](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46849396958) completed successfully. Individually bounded model replies could assemble a translation segment exceeding the existing strict backup contract. The candidate stops both Ollama assembly paths before appending oversized results, counts original separators, and validates all translated final segments including Marian. No truncation or changed source timing; the existing optional-enhancement error path retains the original. Exact-function local adapter replay with actual fragmenter and backup segment/timestamp validators: 5 failed/2 passed before; 7 passed after, plus 10 focused guard/accumulator checks. No full module, HTTP/SQLite, real inference or resource verification. No gate changed. [Evidence](translation-segment-bound-2026-12-02/README.md).


## Strict browser backup Unicode conflict — 2 December 2026

Exact parent `9ffba31` [platform workflow 46860893383](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46860893383) completed successfully. Damaged SQLite TEXT previously raised during cursor decoding before per-record validation. Candidate uses strict backup-only text decoding and existing HTTP 409 guidance; no partial ZIP, silent repair or changed rows. Actual SQLite/HTTP/ZIP exact-function adapter replay: 10 failed/4 passed before, 14 passed after. Healthy English/Greek Unicode across three database encodings and propagation of unrelated SQL errors verified. Full app/restore/browser and outstanding language/provider/resource verification remain pending. No gate changed. [Evidence](backup-text-damage-2026-12-02/README.md).


## Bounded original Greek quote context recovery — 2 December 2026

Exact parent `9caf35d` platform/browser/candidate installation/actual upload passed; [independent QA 46869512318](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46869512318) failed both language jobs (7 automatic translation passes, 4 reviews, 1 error; 5/6 structural summaries). The verified long Greek artifact showed a 220-character truncated compact quote-map note, not a timeout. Candidate discards that note and retains its whole original bounded source group only for eligible Greek quote-bearing maps, retaining all final checks; independent request accounting verifies exact source context. Eight focused and 680 selected local tests passed; all 10 actual request events through failure replayed exactly, eight subsequent inference replies synthetic. Full local collection blocked by missing yt_dlp; actual new inference/semantic/resource verification remains open. No gate changed. [Evidence](greek-quote-truncation-2026-12-02/README.md).


## Explicit financial value/unit preservation — 2 December 2026

Exact parent `2def126` [platform workflow 46880905492](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46880905492) completed successfully. Actual prior Bitcoin-amount recovery corrupted a marker and remains a model-quality failure. Local exact-parent reproduction found swapped/dropped explicit financial units and prefix currency minus signs were not checked, and equivalent signed notation could be rejected. Candidate checks parseable explicit financial value/unit/sign occurrence counts with bilingual equivalent notation, preserving original segments on rejection; bounded one-pass scanning avoids a quadratic intermediate candidate. Initial focused baseline 10 failed/9 passed; candidate 21 passed; 717 selected tests passed on recovered source with verified parent production/evaluator blobs. All 11 completed actual prior outputs passed the narrow new check, not semantic approval. No model inference, full hosted candidate verification or gate closure. [Evidence](translation-financial-units-2026-12-02/README.md).


## Targeted partial-copy translation recovery — 2 December 2026

Exact parent `ffa82ba` [platform workflow 46891517299](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46891517299) passed. Local reproduction found partial copied source-language prose was accepted as completed bilingual output. Candidate detects substantial exact-copy entries amid otherwise changed output, uses the existing single retry for just those entries when no competing recovery applies, preserves other entries and original order, and rejects unresolved partial copies across all translation backends. Exact parent 11 failed/1 passed; 523 selected candidate tests passed including 12 focused cases. All 11 previously completed actual outputs passed this narrow check; no new inference or semantic approval. Exact candidate hosted, provider, speaker and resource gates remain open. No acceptance requirement weakened. [Evidence](translation-partial-copy-2026-12-02/README.md).


## Bounded speaker word expansion — 2 December 2026

Exact parent `a184e8a` [platform workflow 46902742160](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46902742160) passed. Local reproduction found valid long transcripts could exceed the existing 30,000-unit alignment cap after word expansion and lose all optional speaker labels. Candidate reserves whole-segment capacity before allocating word units, retains source text and conservative acoustic evidence with explicit capacity warnings, and does not change caps or thresholds. Exact-function local replay: 5 failed/2 passed before; 7 passed after, including 32,000 synthetic words across 320 segments. No real acoustic inference, full app or measured resource approval. No gate changed. [Evidence](speaker-word-capacity-2026-12-02/README.md).

## Linear-time cascading timing rollback — 2 December 2026

Exact parent `f0033e3` [platform workflow 46913379709](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46913379709) passed. Local reproduction found quadratic full-transcript rescans during sequential optional timing rollback. Candidate checks only adjacent edges of the synchronous restoration frontier, preserving the original decisions and input. Exact-function local replay: 1 failed/6 passed before; 7 passed after, including 600 seeded randomized differential checks. At 3,000 synthetic segments, edge checks fell from 8,999,999 to 11,995; at 30,000 segments the candidate completed in 0.2715 s with 119,995 checks and exact source restoration. These are local algorithm timings, not real inference or machine resource approval. No acceptance gate changed. [Evidence](timing-conflict-frontier-2026-12-02/README.md).


## Bounded speaker provenance and complete acoustic evidence — 2 December 2026

Exact parent `ff37b86` [platform workflow 46925274915](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46925274915) completed successfully. Candidate streams existing model fingerprints in 1 MiB blocks, surfaces unreadable cache files via the optional error adapter, and rejects incomplete acoustic decisions or invalid region references instead of extending labels across missing evidence. Exact-function local replay: 7 failed/1 passed before; 8 passed after. A real synthetic 64 MiB file produced identical SHA-256 with 64.006 MiB versus 2.007 MiB Python traced peak allocation. No actual model inference, full app or whole-machine resource approval. No gate changed. [Evidence](speaker-evidence-bounds-2026-12-02/README.md).


## Speaker embedding batch admission — 2 December 2026

The exact parent `74ab712` unconditionally reshaped returned embeddings, admitting malformed batch axes and nonfloat/overflowing vectors. Candidate validates one finite floating vector per window, stable nonempty width, and nonzero finite norms before clustering. No empty-window model load; valid geometry, padding and CPU thread restoration unchanged. Local exact-function regression replay: 11 failed/6 passed before; 17 passed after, including real CPU Torch tensor operations with a mocked encoder. No real acoustic inference, full app or measured resource approval. No acceptance gate changed. [Evidence](speaker-embedding-admission-2026-12-02/README.md).


## Acoustic turn coverage — 2 December 2026

Exact parent `c5f2530` [platform workflow 46939255278](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46939255278) completed successfully. The default window builder omits near-duplicate tail windows, but the turn builder extended the last speaker label into the unobserved tail and admitted malformed geometry. Candidate leaves uncovered tails explicitly unassigned, validates ordered contiguous geometry and keeps transitions in neighboring window overlap. Fully covered default geometry, independent cluster support and thresholds are unchanged. Local exact-function replay: 12 failed/6 passed before; 18 passed after including 500 seeded randomized controls. Actual acoustic coverage may decrease; a fresh actual acoustic evaluation against unchanged thresholds, full integration and other outstanding release verification remain required. No gate changed. [Evidence](speaker-turn-coverage-2026-12-02/README.md).


## Speaker-window preallocation budget — 2 December 2026

Exact parent `9c9731c` [platform workflow 46951442418](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46951442418) passed. Local reproduction found rejected long acoustic window plans were fully allocated before the existing cap check, and boolean sample coordinates were admitted. Candidate checks exact regular and tail counts before enumeration, retaining admitted window geometry and existing limits. Exact-function local replay: 5 failed/1 passed before; 6 passed after including 1,000 seeded randomized equivalence/budget controls. A synthetic maximum-length rejected plan at 0.25-second hop reduced traced Python peak from 7,612,056 to 800 bytes, not a whole-machine or inference measurement. Full app, candidate hosted, acoustic, language, provider and resource verification remain open. No gate changed. [Evidence](speaker-window-budget-2026-12-02/README.md).

## Clustering admission parity — 2 December 2026

Exact parent `5e46a0b` [platform workflow 46962724479](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46962724479) passed. Local reproduction found overflowing norms could reach cosine distances and invalid types bypassed a readable error; the cluster entry point also lacked a pre-norm capacity check. Candidate enforces existing window cap and finite real norms, preserving valid decisions. Exact-function local NumPy/SciPy replay: 7 failed/4 passed before; 11 passed after, plus 300 seeded differential comparisons. No new acoustic inference, full app or measured resource approval. No gate changed. [Evidence](speaker-cluster-admission-2026-12-02/README.md).

## Current-head actual speaker regression dispatch — 2 December 2026

After `dabfe9a`, the previously source-bound November plan no longer matches the legitimate production changes. A new [source-bound plan](speaker-current-head-2026-12-02/hosted-plan.json) retains the original fixture, models, runtime, exact controller and all acoustic/resource criteria; its 21 source bindings were checked against Git blobs and refreshed. The existing actual speaker workflow now uses that plan for one bounded run. Historical plan and results are unchanged. No result or gate closure is claimed until raw hosted evidence is inspected. [Dispatch record](speaker-current-head-2026-12-02/README.md).


## Actual current-head controlled speaker result and protected Greek reduction — 2 December 2026

Exact parent `226d40d` [controlled speaker workflow 46974794737](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46974794737) passed the original 34.635-second English two-reader fixture: 2 speakers, 85.66% assigned acoustic core coverage, 100% matched purity, 22.404 s, 1,130,930,176 sampled owned-group RSS bytes, 4 logical CPUs. Raw artifact, 21 source bindings, original scorer, resource samples, saved SQLite and five durable exports independently rechecked. This does not close broader timing/speaker/Greek/long-recording or whole-machine resource gates. Exact-parent language QA failed both jobs (7 automatic translation passes, 4 reviews, 1 error; 4/6 structural summary passes). The long Greek map recovery succeeded but the following 3,126-byte reduction returned a 220-character unfinished note. Candidate retains the already-eligible complete quote context through synthesis and reduces intervening generated notes independently, preserving the original byte/progress limits and rejecting insufficient capacity. Local final focused 7 pass/3 fail before, 10 pass after; 704 selected tests passed. Exact actual-request replay matched 13 parent requests through failure and 12 candidate map requests; three subsequent responses synthetic. Full local collection blocked by missing yt_dlp; actual candidate inference and wider gates remain open. No acceptance gate weakened. [Evidence](greek-quote-reduction-2026-12-02/README.md).


## Targeted compact Greek reduction and server diagnostics — 2 December 2026

Exact parent e9d6aff platform/browser/candidate installation/actual upload passed. [Independent QA 46984751482](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46984751482) failed both language jobs (8 translation automatic passes, 3 reviews, 1 error; 5/6 structural summaries). The financial retry received HTTP 500, with no server log retained; its cause remains unknown. The protected original quote succeeded, but a subsequent 1,523-byte ordinary-note reduction returned another truncated 220-character note. Candidate reduces only the whole-note prefix needed for synthesis after earlier reductions, retaining later notes and original quote context intact with unchanged caps/progress checks. Exact local parent 0/2, candidate 2/2; 706 selected tests. Raw offline replay matched all 14 parent requests through failure and first 13 candidate requests; two subsequent replies synthetic (909-byte reduction and 2,759-byte synthesis). Final two selected notes and 11 chapter starts retained; independent accounting passed. Hosted owned-fixture QA now captures bounded server log (YAML/shell and three local controls passed); no additional hosted job or production logging. No actual candidate inference, semantic approval or broad resource/provider/acoustic gate closure. No gate changed. [Evidence](greek-targeted-reduction-2026-12-02/README.md).


## Exact financial-marker inventory and collision admission — 3 December 2026

Exact parent e0731f8 platform/browser/candidate installation/actual upload passed. [Independent QA 46994235453](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46994235453) failed both language jobs (7 automatic translation passes, 4 reviews, 1 error; 5/6 structural summaries). The financial retry returned a corrupted marker, not HTTP500; the actual response remains rejected. Long Greek failed on the first 1,147-byte reduction, before the targeted second reduction. Candidate fixes admission of stray malformed marker tokens and reserves double brackets only on the masked retry, with unmasked fallback for original bracketed prose; exact ordered per-entry marker inventory replaces the fictional example. Parent focused 1/11, candidate 11/11; 693 selected local tests passed. Exact actual transport replay preserves first payload and all retry fields except system text; no new model inference. New prompt is longer and actual compliance/resource effects remain unknown. No gate changed. [Evidence](financial-marker-manifest-2026-12-03/README.md).


## Soft compact Greek reduction planning and actual translation review — 3 December 2026

Exact parent b4783de platform/browser/candidate installation/actual upload passed. [Independent QA 47003059670](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47003059670) completed translation with 8 automatic passes, 4 reviews, zero errors; summary remained 5/6 structural passes. All 12 actual translations inspected: material meaning errors remain even in automatic passes. Long Greek reached the targeted 909-byte second reduction but hit the 220-character incomplete-note limit, also treating recording offsets as event times. Candidate uses the existing soft 150-character target for whole-note prefix sizing and explicitly distinguishes recording offsets from real event dates/times, retaining actual attribution. Exact parent 0/2, candidate 2/2 focused; 693 selected local tests passed. Exact raw parent transport replay matched 21 events; candidate matched 12 map inference payloads, uses counterfactual first reduction response and two synthetic replies. Second input 909 to 702 bytes; one additional complete note retained, 11 authentic chapter starts and independent accounting verified. No new actual inference or gate closure; full local collection blocked by missing yt_dlp. [Evidence](greek-compact-prefix-2026-12-03/README.md).


## Native direct Greek summary and exact candidate-artifact handoff — 3 December 2026

Exact parent 455f07d platform/browser/fresh checkout/actual upload passed. [Independent QA 47011990581](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47011990581) translation completed 8 automatic passes, 4 reviews, zero errors; summary regressed to 4/6 structural passes. Direct Greek quotation/correction timed out at 240 seconds (server logged 1,098 generated tokens immediately before HTTP500), and long Greek failed on the first compact reduction at the existing incomplete-note guard. [Candidate archive 47011990585](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47011990585) upload passed but download-by-name failed before install; its exact artifact later retrieved and unchanged archive validator passed 3,139 members. Candidate uses native Greek direct grounding with unchanged schema, source, decoding and deadline; existing long-synthesis instructions unchanged. Actual eight-event direct parent replay exact; candidate differs only in two Greek system strings, with one counterfactual and one synthetic Greek reply. New prompt is larger and real speed/quality unknown. Candidate artifact workflow validates exact upload ID and retries download once cleanly after 15 seconds, with unchanged fatal final failure/provenance/install checks. 727 selected local tests and 8 subtests passed; full local collection blocked by missing yt_dlp. Fresh candidate hosted inference and archive install remain required; no release gate weakened. [Evidence](native-greek-direct-and-artifact-handoff-2026-12-03/README.md).


## Exact-ID download directory and direct Greek rollback — 3 December 2026

Exact parent ab9d500 platform/browser/fresh checkout/actual upload passed. [Candidate archive 47020410313](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47020410313) successfully downloaded and verified artifact ID 15676609729, but the installer used its parent directory instead of the observed artifact-name subdirectory and failed before extraction. Exact archive independently validated 3,143 members. Candidate explicitly retains non-merged download layout on both attempts and points the unchanged installer at the exact named subdirectory. Bash/real validator nested-layout reproduction: 2 failed/15 passed before, 17 passed after with 8 subtests. [Independent QA 47020410478](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47020410478) completed translation 8 automatic passes, 4 reviews, zero errors (semantic unreviewed); summary regressed to 3/6 structural passes, both short Greek requests timed out and long Greek again returned an incomplete reduction. Candidate rolls back only the failed direct native prompt experiment to exact 455f07d production source, preserving all other ab9 changes except adapted prompt contract tests. All eight earlier direct transport events replayed exactly (including timeout); only the two Greek system strings change vs ab9, from 2,692 to 1,400 bytes. 721 selected local tests and 8 subtests passed; full local collection blocked by missing yt_dlp. Earlier direct results were not adequate, new model quality unverified; no acceptance gate changed. [Evidence](candidate-download-layout-and-greek-direct-rollback-2026-12-03/README.md).


## Non-thinking model rejected and regular summary-note completion — 3 December 2026

The isolated [actual alternative summary evaluation 47035237573](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47035237573) completed all six cases (5/6 previous structural passes; long Greek failed; no semantic approval). Sampled owned-group peak 4,407,914,496 bytes, four CPUs, 1,746.322 seconds including model acquisition; cleanup complete. Actual English long output exposed four incomplete 420-character ordinary map notes admitted despite normal JSON stop, with significant factual omissions in final output. Candidate rejects unfinished regular cap-size notes before synthesis and strengthens the independent replay check; actual four old notes rejected. This is fail-closed validation, not successful recovery or new inference. Local focused 7 failed/8 passed before, 15/15 after; 773 selected tests plus 32 subtests passed. Full local collection blocked by missing yt_dlp. The alternative remains unadopted; no acceptance requirement weakened. [Evidence](regular-summary-note-completion-2026-12-03/README.md).


## Recording-offset separation in exact selected Greek notes — 3 December 2026

Exact parent a1bb36a platform/browser/candidate archive passed; [independent QA 47043020426](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47043020426) summary only 2/6 structural passes. Long Greek first compact reduction again returned an unfinished 220-character note and treated recording offsets as event times. Candidate removes only the recording-offset wrapper from already verified exact enum selections before reduction/synthesis, retaining selected speech, speaker, authentic chapter starts and whole original quotation context. Independent checker reconstructs the transformation from source. Exact parent transport replay 20/20; candidate actual map requests 12/12, three later synthetic replies, first reduction 1,147 to 1,105 bytes, 11 authentic chapter starts retained. Local focused 0/3 before, 3/3 after; 841 selected tests plus 32 subtests passed. No fresh model inference or semantic approval; full local collection blocked by missing yt_dlp. No gate changed. [Evidence](greek-summary-offset-separation-2026-12-03/README.md).


## Balanced dense English summary maps — 3 December 2026

Exact parent 84ee66b platform/browser/candidate archive/fresh Linux/actual upload passed. [Independent QA 47050332504](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47050332504) completed translation with 7 automatic passes, 4 reviews, 1 error; summary 4/6 structural passes (both direct Greek completed, both long summaries rejected). Actual English first 2,954-byte seven-segment map returned an unfinished 420-character note. Candidate splits dense long English groups once at real source boundaries, preserving all source parts and original closing group, unchanged hard byte/generation limits and completion guards. Exact fixture now six maps instead of four; first group 1,686 and 1,267 bytes. Parent focused 2/3, candidate 3/3; selected local suite 959 passed plus 32 subtests. No new actual inference; extra maps may increase total runtime/reduction cost. Full local collection blocked by missing yt_dlp. Long Greek still fails compact reduction; semantic approval and wider gates remain open. No gate changed. [Evidence](english-summary-map-density-2026-12-03/README.md).


## Paragraph-framed near-copy translation retry — 3 December 2026

Exact parent cae47e6 platform/browser/candidate archive/fresh Linux/actual upload passed. [Independent QA 47056987195](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47056987195) translation 7 automatic passes, 4 reviews, 1 error; summary 4/6 structural passes. Both long summaries still fail, including English after density split. Actual near-copied English archive fragment returned a truncated English copy on retry. Candidate uses two or more existing paragraph entries within the unchanged single retry and byte/item budget when a lone near-copied core qualifies; validates each before exact-separator reassembly and all original guards. Actual parent 3/3 transport replay; candidate first request and unload exact, changed retry synthetic mixed failure rejected. 28 focused, 489 translation and 708 selected translation/summary tests passed; broader local run failed/timed out, no full suite pass. New real inference and broader gates remain open; no acceptance requirement weakened. [Evidence](translation-paragraph-retry-2026-12-03/README.md).


## Raw-source paragraph translation retry — 3 December 2026

Exact parent 7d81bf1 platform/browser/candidate archive/fresh Linux/actual upload passed. [Independent QA 47066641985](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47066641985) returned 7 automatic translation passes, 4 reviews, 1 error; 3/6 structural summaries. Both JSON-framed recovery paragraphs again copied English with identical numeric and terminology corruption. Candidate changes only the narrow paragraph retry input protocol to raw original text with explicit paragraph count, preserving the strict output array, original source, byte/item admission, numeric/copy checks, model, deadline and retry limits. Parent 25/30 and candidate 30/30 focused protocol controls; 696 combined selected tests. Exact actual parent replay 3/3; candidate first/unload match, retry non-message fields match and counterfactual old reply still rejected. User payload shrinks 868 to 745 bytes; total ASCII-escaped request grows 3238 to 4068 bytes. No new actual inference or semantic approval. Both long summaries remain blocked, short Greek quotation/correction timed out. No gate changed. [Evidence](translation-raw-paragraph-retry-2026-12-03/README.md).


## Target-language paragraph omission — 3 December 2026

Exact parent 99a5dfd platform/browser/candidate archive/fresh Linux/actual upload passed. [Independent QA 47075337819](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47075337819) translation completed 12/12 (7 automatic passes, 5 reviews, zero errors), but the actual long English-to-Greek archive translation silently omitted an entire second paragraph from its first request, and material meaning errors remain. Summary failed (3/6 structural passes). Candidate detects fewer paragraph blocks in known English/Greek translations, reuses the existing single raw-source paragraph-array recovery for eligible lone cores and rejects unrecovered omissions before saving; final guard also covers other backend paths. Existing retry/resource limits unchanged. Local 686 selected tests including 13 focused controls passed; actual source/reply matched regression exactly, recovery replies synthetic. A legitimate paragraph merge may be rejected; correct paragraph count does not prove meaning. Actual candidate inference and wider gates remain open. No acceptance gate weakened. [Evidence](translation-paragraph-loss-2026-12-03/README.md).


## Explicit weekday substitution recovery — 3 December 2026

Exact parent e366ab9 platform/browser/candidate archive/fresh Linux/actual upload passed. [Independent QA 47086196194](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47086196194) completed translation 8 automatic passes, 4 review, zero errors; summary 4/6 structural passes. Actual English-to-Greek paragraph recovery restored both paragraphs but changed Tuesday to Monday; reverse long translation changed Thursday to Friday. Candidate adds context-sensitive weekday mapping, bounded shared recovery and per-paragraph/batch/final guard; a weekday-specific retry must restore the named days. Ambiguous ordinal/name uses are skipped, not a complete semantic validator. Parent 19/19 exact transport replay; candidate matched seven original events except system mapping, rejected both retained wrong replies (one counterfactual retry; synthetic cleanup). 14/22 focused parent, 22/22 candidate; 745 selected tests. New actual inference and wider gates remain open; the shared retry can be consumed earlier. No gate changed. [Evidence](weekday-translation-recovery-2026-12-03/README.md).


## Protected Greek genitive weekday retry and rejected compact summary — 3 December 2026

Exact parent 3213bb4 [independent QA 47096036065](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47096036065) passed API/fresh Linux/actual upload; translation 8 automatic passes, 3 reviews, 1 error and summary 4/6 structural passes. The real Greek-to-English retry repeated Thursday as Friday identically. Candidate protects only conservative explicit genitive weekdays with exact ordered per-entry markers within the existing shared retry and input bounds; ambiguous names, fragment edges and competing recoveries retain old behavior. Parent full actual transport replay 8/8; candidate 7/8 exact plus changed retry messages, actual wrong response rejected, synthetic isolated marked correction accepted. 770 selected tests passed. Separate compact Greek summary run 47127699744 again exhausted 384 tokens on its first window, no Greek result; no adoption or redundant experiment dispatch. No semantic approval or gate closure. [Evidence](protected-genitive-weekdays-2026-12-03/README.md).


## Proactive reference protection after spent recovery — 3 December 2026

Exact parent 67cb519 platform/browser/archive/fresh Linux/actual upload passed. [Independent QA 47137631543](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47137631543) translation 8 automatic passes, 3 reviews, 1 error; summary 3/6 structural passes. Actual weekday marker retry succeeded, but later B-19 became B-1:9 with no remaining retry. Candidate proactively protects a single eligible code in a later one-core bilingual request using existing bounded marker logic and strict output admission. No extra inference. Parent exact transport replay 11/11; candidate 10/11 exact with only final inference messages changed, old actual reply rejected, synthetic marker reply completes phase (semantic errors still remain). 739 selected tests including 49 focused reference/weekday tests. No fresh candidate inference or gate closure. [Evidence](spent-retry-reference-protection-2026-12-03/README.md).


## Reference entry entity-type protection — 3 December 2026

Exact parent d237771 [independent QA 47148840633](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47148840633) completed translation with 8 automatic passes, 4 review cases and zero errors; summary 4/6 structural passes. Platform/browser/archive passed. The previous proactive marker actually preserved B-19, but the model changed the referenced entry into a recording. Candidate adds a narrow source-scoped terminology hint and final role guard. Parent actual transport replay 11/11; candidate 10/11 exact, final prompt changed, old actual response rejected and synthetic corrected noun accepted. 757 selected local tests passed. No additional inference, semantic approval or gate closure. [Evidence](reference-entry-role-2026-12-03/README.md).


## Explicit object-color substitution — 3 December 2026

Exact parent 7098998 platform/browser/archive/fresh Linux/actual upload passed. [Independent QA 47196166390](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47196166390) completed 12 translations (8 automatic passes, 4 review, zero errors); summaries 4/6 structural. The actual accepted objects-and-times case changed a blue cable to green. Candidate checks conservative adjacent color/object associations in both directions, uses the existing shared single retry, requires restoration of the detected conflicting pair and rejects unresolved conflicts. Parent actual transport replay 2/2; candidate first request and unload exact, one counterfactual retry rejected, synthetic corrected color accepted. 830 selected local tests including 20 focused controls passed. No fresh model inference or semantic approval; both long summaries remain blocked. No gate changed. [Evidence](translation-object-color-2026-12-03/README.md).


## Isolated explicit-color recovery — 4 December 2026

Exact parent 8aeef8a [QA 47206627884](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47206627884) passed API/fresh Linux/actual upload, platform/browser/archive workflows passed separately. Translation regressed to 6 automatic passes, 4 review, 2 errors; summary 2/6 structural passes. Actual color retry repeated green cable and corrupted a neighboring action; long archive retry copied only the first English paragraph after yellow box became red. Candidate retries only affected entries on color-only defects and reuses bounded raw paragraph-array retry for eligible single cores, preserving final validation and shared retry limits. 751 selected local tests; parent exact replay 11/11, candidate 9/11 exact with only the retry changed in each case; synthetic minimal correction completes both, not fresh inference. No gate changed. [Evidence](isolated-color-recovery-2026-12-04/README.md).


## Continuation evidence — 2026-12-04: ordered source timing

See [ordered source timing](timed-source-order-2026-12-04/README.md) for the actual rejected English summary experiment, the production timestamp admission correction, local verification and outstanding limitations. No release gate has been weakened or closed by this checkpoint.


## Continuation evidence — 2026-12-04: backup chronology

See [backup chronology admission](backup-chronology-2026-12-04/README.md) for exact-parent hosted outcomes (including live-source and language failures), the atomic backup validation correction and local verification. No release criteria weakened or closed.


## Isolated raw translation and Greek summary label admission — 4 December 2026

[Evidence](isolated-translation-summary-echo-2026-12-04/README.md): exact parent 3d224ea achieved six of six actual structural summary passes, but long Greek summary was an instruction label and omitted important facts. Candidate rejects that label and changes the Greek synthesis prompt; existing isolated translation retry now sends raw selected text and validates it independently. Parent actual translation still 7 automatic passes, 4 reviews, 1 error. Local selected tests and exact parent transport replays verified; no fresh candidate inference or semantic approval. No acceptance gate weakened or closed.


## Request-local translation guidance — 4 December 2026

[Evidence](translation-request-context-scope-2026-12-04/README.md): exact parent 2ae5482 actual translation finished all twelve cases (8 automatic passes, 4 reviews, zero errors); isolated color retry restored yellow box and time, but major semantic errors remain. Actual summary evaluation was cancelled after three English structural passes and three Greek failures; retained evidence distinguishes the two timeouts from synthesis disconnection. Candidate scopes contextual hints to actual request/retry fragments instead of the entire transcript. Parent replay 44/44, candidate 42/44 exact with only two archive system messages shortened; 888 selected local tests pass. No fresh model inference or semantic approval. No acceptance gate weakened or closed.


## ASGI dependency compatibility recovery — 4 December 2026

[Evidence](asgi-dependency-compatibility-2026-12-04/README.md): exact parent 087b22c platform/API/launcher/browser/archive-install workflows failed; the actual traceback is FastAPI telemetry calling an incompatible get_logger signature, after OpenTelemetry API resolved to 1.46.0 instead of the previous passing 1.45.3. Language and actual speech jobs were skipped. Candidate temporarily pins the last passing telemetry API and adds a manifest guard and real minimal ASGI request test. Local parent 1/2, candidate 2/2 on older installed framework; exact hosted runtime recovery remains unverified. No acceptance gate weakened or closed.


## Bounded live-source evidence recovery — 4 December 2026

[Evidence](bounded-live-source-evidence-2026-12-04/README.md): exact ea1a294 hosted API/installation/browser/actual upload recovered; language and live-source suites failed. Actual Dailymotion ASR saved 83 segments, with one correctly clamped raw end. The obsolete raw-equality assertion blocked batch exercise. Candidate independently verifies bounded projection and retains the original frozen raw timing tolerance and all anchor checks; actual parent raw timing remains a failure. 43 focused tests passed; broad local 436 passed and one missing-dependency failure. No gate changed or closed.


## Continuation checkpoint — 9 December 2026: link and batch form envelopes

[Evidence](link-batch-form-envelope-2026-12-09/README.md): extend the existing pre-parser request cap to link/batch forms at 1 MiB while retaining all existing supported input limits. Real local ASGI parser tests 4/12 parent, 12/12 candidate; no full application or real acquisition verification. Exact parent six hosted runs failed with unavailable execution logs. No acceptance gate weakened or closed.


## Continuation checkpoint — 9 December 2026: strict batch options JSON

[Evidence](batch-options-json-safety-2026-12-09/README.md): reuse the existing strict JSON decoder for durable batch settings, rejecting non-finite numbers and escaped unpaired surrogates while preserving valid extra keys and native SQLite encodings. Real SQLite decoder tests 3/27 parent, 27/27 candidate. Shared claim/read decoder tested in isolation; worker and full application integration not verified. All six exact-parent hosted workflows failed without available execution logs. No release criteria weakened or closed.


## Continuation checkpoint — 9 December 2026: durable batch library links

[Evidence](batch-library-link-integrity-2026-12-09/README.md): suppress malformed or cross-job durable library links in batch views and reject writes against damaged stored pointers. Real SQLite focused tests 3/22 parent, 22/22 candidate. Full app, archive and worker execution remain unverified. No acceptance gate weakened or closed.


## Continuation checkpoint — 9 December 2026: worker acknowledgement identity

[Evidence](batch-ack-identity-2026-12-09/README.md): reject new cross-job and malformed journal links on acknowledgement; successful completion requires the job's own transcript ID. Actual SQLite file controls 9/33 parent, 33/33 candidate. Full app and real worker remain unverified; no gate weakened or closed.


## Continuation checkpoint — 9 December 2026: worker acknowledgement text admission

[Evidence](batch-ack-text-admission-2026-12-09/README.md): reject malformed worker display fields and damaged stored titles before copying them into the durable batch journal. Actual SQLite focused regression 3/31 parent, 31/31 candidate (two encoding-inapplicable cases skipped). Full application and worker remain unverified; no gate weakened or closed.


## Continuation checkpoint — 9 December 2026: new batch journal admission

[Evidence](batch-create-admission-2026-12-09/README.md): strict round-trip validation before durable batch creation and cleanup of failed in-memory reservations. Local real SQLite 3/66 parent, 66/66 candidate; isolated route 4/5 parent, 5/5 candidate. Full integration and actual media/model results remain unverified. No acceptance gate weakened or closed.


## Continuation checkpoint — 9 December 2026: library edit journal identity

[Evidence](library-batch-edit-identity-2026-12-09/README.md): isolate title propagation to the edited transcript's own job and preserve damaged pointers. Actual SQLite regression 3/36 parent, 36/36 candidate with extracted production helpers. Full app, browser and live media/model verification remain open; no acceptance gate weakened or closed.


## Continuation checkpoint — 9 December 2026: closing highlight context

[Evidence](highlight-closing-context-2026-12-09/README.md): retain bounded English/Greek final decisions and their mandatory qualifying continuation when optional neighboring context prevents selection. Exact production-module local regression 5/11 parent, 11/11 candidate. Constructed development cases only; no full app or fresh model/semantic evidence. Exact-parent hosted platform logs unavailable. No acceptance gate weakened or closed.


## Continuation checkpoint — 9 December 2026: non-closing highlight context

[Evidence](highlight-middle-context-2026-12-09/README.md): bounded high-priority non-closing dependency groups now participate in ordinary source-highlight ranking when oversized optional neighbors would otherwise exclude them. Full production module local regression 14/20 parent, 20/20 candidate, including previous closing controls; existing synthetic fallback digest unchanged. A 6,000-segment local selector measurement is retained separately from whole-application resource evidence. Constructed cases, no fresh model or complete frozen-corpus approval. Parent hosted execution logs unavailable; no release gate weakened or closed.


## Continuation checkpoint — 9 December 2026: saved highlight coverage notices

[Evidence](highlight-notice-integrity-2026-12-09/README.md): reject stored excerpts with contradictory speech/coverage notices, and admit cumulative source bytes and segments before reconstruction. Exact extracted production validation and helper regression 10/23 parent, 23/23 candidate; no full app or fresh model evaluation. Exact-parent hosted workflows failed with unavailable logs. No acceptance gate weakened or closed.


## Continuation checkpoint — 9 December 2026: bounded ZIP backup members

[Evidence](backup-zip-member-bounds-2026-12-09/README.md): reject forged stored/DEFLATE member sizes before restore and bound the read to the admitted size plus one byte. Full production backup module with actual SQLite and extracted library helpers: 18/31 parent, 31/31 candidate; a malformed 8,819-byte archive formerly expanded 8 MiB of hidden manifest content and imported a row, now rejected with much lower measured Python allocation. Generated v1/v2 and uncompressed ZIPs still supported; externally recompressed alternate codecs explicitly rejected. No full app or cross-platform verification, no release gate weakened or closed.


## Continuation checkpoint — 9 December 2026: complete bounded DEFLATE streams

[Evidence](backup-deflate-completion-2026-12-09/README.md): reject checksum-valid truncated or trailing compressed streams before database access, with bounded raw DEFLATE reads. Full backup module and real SQLite: 64/76 parent, 76/76 candidate; 107 combined with prior ZIP suite. Full application and native model execution remain unverified. No release gate weakened or closed.


## Continuation checkpoint — 9 December 2026: Windows launcher identity

[Evidence](windows-launcher-identity-2026-12-09/README.md): Windows entry point now delegates to the existing identity-checked, lock-serialized launcher before opening its default browser. Foreground child lifecycle and exit status retained; existing instance not stopped. Local real loopback and minimal ASGI child plus concurrency controls: 15/15. Native Windows, full app and media/model execution unverified; no acceptance gate weakened or closed.


## Continuation checkpoint — 9 December 2026: absolute launcher health deadline

[Evidence](launcher-health-deadline-2026-12-09/README.md): the existing health probe's idle timeout could be extended by a trickling response. The launcher now interrupts only its own loopback connection at an absolute deadline and releases its lock without spawning another process. Real sockets: 3/7 parent, 7/7 candidate; 11/11 combined with exact prior concurrency suite. Native Windows/macOS, full app and media/model execution remain unverified. No acceptance gate weakened or closed.


## Continuation checkpoint — 9 December 2026: offline bundle requested extras

[Evidence](offline-bundle-extras-2026-12-09/README.md): actual pip accepted missing requested and transitive extras under the prior offline install checks. Candidate validates installed extras with the local-only dry-run resolver and rejects direct references/options before environment creation. Local miniature wheel installation suite 21/21 including nine new controls (parent 3/9). Real full dependency bundle, complete app and speech/language quality remain unverified; no acceptance gate weakened or closed.


## Continuation checkpoint — 9 December 2026: resumed hosted execution

[Evidence](hosted-suite-recovery-2026-12-09/README.md): exact parent a038ad8 hosted fresh Linux installation, candidate archive installation and real Chromium upload/browser suite (37/37) passed. Actual Ubuntu and independent Python 3.11 unit/API logs each show 39 failures in four older fixture contracts, blocking the remaining independent real upload and language jobs. Candidate corrects those fixtures while retaining production admission checks and adding explicit negative controls. Exact-candidate hosted verification pending; no acceptance gate weakened or closed.


### Resumed hosted verification and macOS fixture follow-up

Exact feature head 6b8f6b8 passed the Ubuntu and both independent Python API suites (each 3795 passed, 26 skipped, 56 subtests), real English upload and all 37 real Chromium checks, fresh Linux and source archive installation. The app-name recognition error remains, and both language model jobs were still running. Both macOS jobs failed the same bound-but-not-listening socket fixture. A separately staged correction tests refused/timeout outcomes without changing production behavior; 38 local launcher tests passed, including real loopback sockets/child. Preserve ongoing model execution and merge the staged delta only after checking the exact latest feature head. [Evidence](hosted-suite-recovery-2026-12-09/README.md). No release gate weakened or closed.


## Continuation checkpoint — 9 December 2026: publication voice

[Evidence](translation-publication-voice-2026-12-09/README.md): exact-parent model evaluation completed with 10/12 automatic translation passes (2 reviews, no errors) and 5/6 structural summary passes. Long Greek summary still failed with bounded reduction warning. The actual automatically passing English-to-Greek development case confused publisher and published object. Candidate adds request-local guidance and narrow final rejection of that conflict, preserving active and valid passive paraphrases. Exact parent transport replay 2/2; candidate 2/2 except first system hint, actual bad reply rejected, synthetic corrected entry accepted. 932 selected translation tests passed, including 12 focused. No actual candidate inference or gate closure. The staged launcher fixture correction is included; both Windows and macOS native verification remain pending.


## Continuation checkpoint — 10 December 2026: Greek summary recompression

[Evidence](greek-recompression-numeric-integrity-2026-12-10/README.md): exact-parent cf277f9 platform (Ubuntu/Windows/macOS), browser, archive, fresh Linux and real upload passed; actual default translation 10 automatic passes and two reviews, with the prior publication verb corrected. Actual long Greek summary still failed with 3506 note bytes against 3200. Candidate replaces the stalled singleton's conflicting task with a shorter dedicated recompression prompt, and preserves the prior note when a rewrite changes explicit digit expressions. Exact parent transport replay 30/30, candidate 26/30 exact plus four changed system prompts, both reproduce bounded failure with old replies. Three integrated numeric drift controls fail parent and pass candidate; 1290 selected local tests pass. No fresh candidate inference or gate closure.


## Continuation checkpoint — 10 December 2026: cap-saturated recompression

[Evidence](greek-recompression-cap-stall-2026-12-10/README.md): exact-parent structural summary 4/6; direct Greek timeout and long Greek failure at a single 100-character recompression fact. Candidate rejects the entire rewrite and preserves the previous note while trying other bounded groups. Actual transport replay 24/24 exact on both; candidate reaches a new request beyond capture. Local combined 1293 passed; no new model inference or gate closure.


## Continuation checkpoint — 10 December 2026: indexed direct Greek summaries

[Evidence](greek-direct-indexed-2026-12-10/README.md): exact-parent platform/browser/archive/fresh Linux/actual upload passed; real translation 10 automatic passes and two reviews, but summary 3/6 structural (both direct Greek requests reached 240 seconds; long Greek failed bounded reduction). Candidate generates complete direct Greek summary sentences once and selects key points by integer references, then projects to the unchanged public result. Source, timeout, model and prior content guards retained; maximum generated tokens lowered from 2048 to 1024 for this scoped route. Exact parent 4/4 transport events replayed and both timeouts reproduced; candidate source and cleanup preserved with synthetic replies. 369 focused and 1442 combined local tests passed. No fresh candidate inference or gate closure.


## Continuation checkpoint — 10 December 2026: indexed Greek aggregate length

[Evidence](greek-indexed-aggregate-length-2026-12-10/README.md): exact-parent indexed Greek direct requests finished at 159.915 and 153.483 seconds instead of timing out, but copied all source sentences verbatim and were correctly rejected. Candidate extends the existing English direct aggregate length rule to substantial Greek, explicitly requests combined facts and final actions, and independently rejects oversized saved projections. Four new replay controls fail parent and pass candidate; 1,353 selected local tests pass. Long Greek remains a bounded synthesis failure (1,201.924 seconds); English automatic passes also include semantic omissions. No fresh candidate inference or gate closure.


## Continuation checkpoint — 10 December 2026: Greek bounded synthesis experiment

[Evidence](greek-window-synthesis-trial-2026-12-10/README.md): exact-parent real summary failed all three Greek cases. Actual captured long-case replay reproduced reduction failure and missing volunteer counts. Implemented an isolated two-window synthesis plus ID-selection experiment with per-note lexical count and quotation-context checks; 396 local summary controls passed including 23 new tests. Path-scoped actual-model trial uses the same pinned runtime and model. No production default change, fresh inference claim, semantic approval or gate closure.


## Continuation checkpoint — 10 December 2026: source-highlight speaker attribution

[Evidence](highlight-speaker-presentation-2026-12-10/README.md): actual Greek window trial failed after 234.025 seconds with a clipped correction, correctly rejected; no promotion. Exact-parent platform/browser/archive/fresh Linux/actual upload passed, summary 3/6 structural. Candidate preserves source-bound speaker turns in UI and Markdown, with literal labels and speech, explicit missing labels and unchanged canonical JSON. Local 120 tests + 24 subtests passed, new tests parent 3/5 vs candidate 5/5; real Chromium isolated renderer parent 4/5 vs candidate 5/5. Full HTTP/browser local execution administrator-blocked, new hosted check pending; no fresh native inference or release gate closure.


## Continuation checkpoint — 10 December 2026: live bounded decoder observation

[Evidence](live-bounded-decode-observer-2026-12-10/README.md): actual exact-parent Dailymotion recognition completed (734.1453125 seconds, 74 segments), but the live observer still wrapped only Faster Whisper's old decoder aliases. Dailymotion, silence and noise QA lacked audio_decoded evidence; batch/restart not exercised. Corrected binding to the bounded production frontend, retaining fallback observers and all strict checks. Local actual server-wiring regression 1/3 parent, 3/3 candidate with synthetic native boundaries; combined 77 passed, four native parity cases skipped. Five provider access failures remain. Exact-parent hosted browser 38/38, including speaker presentation. No fresh candidate inference or gate closure.


## Continuation checkpoint — 10 December 2026: native indexed Greek array budget

[Evidence](greek-indexed-native-array-budget-2026-12-10/README.md): exact-parent live Dailymotion, actual mixed success/error batch, silence/noise and restart with two records and identical batch export passed; five provider acquisition failures remain. Exact-parent summary still 3/6 structural, including both direct Greek near-copies and long Greek bounded synthesis failure. Candidate constrains native sentence array and reference counts against the existing target, and independently rejects schema-ignoring over-count replies. Ten new controls, 1364 selected local tests, two actual captured direct responses replayed and rejected. No fresh candidate inference or gate closure.


## Continuation checkpoint — 10 December 2026: count-aware Greek direct grammar trial

[Evidence](greek-direct-count-budget-2026-12-10/README.md): exact-parent real model still failed all Greek summaries, including direct outputs of 731/810 characters versus ceilings 654/644. The isolated count-aware schema trial mathematically bounds total joined prose and independently rejects ignored/saturated caps; exact source archive recovered and verified. 22 new local controls, 518 combined tests passed; both actual prior oversized responses rejected by new schema and validator. Path-scoped actual inference pending. Production and all release requirements unchanged; no semantic approval or gate closure.
