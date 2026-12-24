# Summary prompt and real-model diagnostic follow-up — 30 November 2026

Parent: `0f8180ebb54901182f0d95978ffa1ff9c3e598bf` on `feature/linkscribe-v03-reliability`, draft PR #2. Version remains 0.3.0.

## Exact observed failure

The exact-head independent QA run [46328930052](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46328930052)
used Ollama 0.40.12 and the configured `qwen3:4b` Q4_K_M model
(digest `359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7`).
Its complete twelve-case translation evaluation reported six automatic passes,
three review flags and three errors. The three errors were:

- The elapsed-duration case was correctly rejected by the new guard after the
  model rendered an elapsed twelve-minute transcription as a future start delay.
- The Bitcoin amount case was correctly rejected after `5,000 sats` became
  `5,00.000 sats`.
- The long Greek-to-English case was rejected because numeric values changed.

The remaining automatic statuses are indicators only. Independent semantic
quality is still unreviewed; retained output includes material name/object/
approval-wording errors and an incomplete long Greek translation.

The same workflow's actual smoke integration reached the real summary model,
but the summary instruction-echo guard rejected its output. The job remained
`done` with a visible summary warning and preserved transcript. The smoke
script then asserted `job.status == "done" and not job.warnings` and exited
before inspecting the saved translation, export routes or Greek direction.
Consequently `integration.json` in the artifact is zero bytes. This was not a
successful summary or integration result. The actual artifact is workflow
artifact `15337762724`, ZIP SHA-256
`7f72248bc3a58c68f7eb6192809ef5d006fa1b9731949b75c2169be5835177d8`.

## Production summary candidate

The shared summary grounding now explicitly forbids describing the summarization
task, repeating instructions or returning a generic placeholder. It also asks
that every final key point be a distinct, complete proposition grounded in the
transcript. This wording applies to direct summaries, excerpt notes, reductions
and final synthesis; it contains no case-specific answer, name or expected fact.

The final result validator now rejects key points that are duplicates after
NFKC, case-folding, punctuation normalization and whitespace collapse. It does
not attempt fuzzy semantic similarity and does not silently remove or rewrite
points. Near-duplicates, fragments and factual contradictions still require
independent review.

## Real-model smoke diagnostic correction

The smoke observer now retains, for every actual `/api/chat` request, the
complete test prompt messages, configured task/model/options/schema and the
parsed response content plus completion/token/timing fields. A transport
exception is recorded against its request before being re-raised. The captured
inputs are internally authored smoke text, not user recordings.

The smoke integration processes both original English and Greek directions even
when one optional summary fails. It separately checks original transcript
persistence, translated segment metadata, translation exports, summary
availability/expected 404s, ZIP members, model task identity and unload controls.
It writes a complete JSON report before returning nonzero for any warning,
missing/rejected summary or integration error. Thus the original summary gate
remains strict while later evidence is no longer lost to the first warning.

## Verification scope and limitations

New deterministic tests verify that the production summary prompt carries the
generic no-placeholder/distinct-point guidance, that exact normalized duplicate
points are rejected, and that distinct points remain in source order. The
existing exact summary-placeholder rejection remains unchanged.

The actual model run on the candidate commit must be reviewed separately. A
synthetic request-builder test cannot establish that Qwen follows the prompt;
the previous exact-head artifact proves that the duration guidance was ignored
by the model even though the guard correctly rejected its output. The smoke
integration is expected to remain red if the model still returns a placeholder
or other invalid summary. No result is pre-scored as acceptable.

No default model, decoding options, provider policy, transcript source, chunk
budget, response schema, memory cap, timeout, validation set or acceptance
threshold changed. No fresh validation corpus was opened. Translation errors,
summary fidelity, ASR/speaker meaning, permitted live-provider acquisition and
whole-machine resource fit remain release blockers.

## Exact source and next check

The new checkpoint is a direct child of the parent above. The branch update
uses an expected-head check; if the branch moves concurrently, the new commit
must not replace it. Exact-head hosted unit/API, browser, installation, upload
and actual Ollama outputs are required before any broader claim.


## Exact-head structural result

The parent candidate `e71f0ddf26d48f61ceaaa79c4370e356538b6cb2` completed
[hosted workflow 46338085517](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46338085517):
Ubuntu passed 1,105 tests and 54 subtests; Windows and macOS each passed 1,099
tests and 54 subtests, with six Linux-specific process-control tests skipped on
each non-Linux platform. All three jobs succeeded. This confirms the summary
prompt-contract, normalized duplicate-point and existing application tests on
that exact parent.

The follow-up additionally stores the persisted translation and summary objects
in the real-model smoke report, records non-summary warnings even when a summary
warning is also present, and adds a syntax test for the smoke script itself.
These small harness corrections require their own exact-head hosted test. No
actual Ollama generation was run on the new prompt in this workflow; model
compliance and semantic quality remain unverified.

## Follow-up exact-head structural result

The follow-up source checkpoint `5bc6edd3fdb485ba3f4f833f1f693c136e3ad528`
completed [hosted workflow 46338511085](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46338511085):
Ubuntu passed 1,106 tests and 54 subtests; Windows and macOS each passed 1,100
tests and 54 subtests, with six Linux-specific process-control tests skipped on
each non-Linux platform. All three jobs succeeded. The added AST test confirmed
that the revised real-model smoke script parses on all three platforms.

This run did not start Ollama or execute the two-language smoke. The prompt's
effect on generated summaries, actual translation quality and the smoke
report's live export checks remain unverified. The next actual local-model run
must be inspected from its retained request/response artifact; no semantic
approval follows from this structural result.
