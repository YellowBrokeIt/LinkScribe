# Independent Greek schedule projection observer — 22 December 2026

Parent: ce60a860e469d57e9350715870b12894e31e4bcb. Draft PR #2. The exact-parent push and PR platform tests, browser QA and candidate archive installation completed successfully. Independent QA run [50962778000](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50962778000) failed on the actual long Greek case and consequently the aggregate. Its long-case job 157330300060 completed 840.727 seconds of case execution, not a timeout.

Downloaded native artifact 17508514559; ZIP SHA256 `3ae396ae3efe3fa97fe5745c305412621f6e796ab25b2fa41a762c657095da40`. Exact parent candidate archive artifact 17507001647; outer SHA256 `2feec833d2b954a9bf74da58b8c5b90d628f6ff0a61e421f1eff87026b12def0`, inner source ZIP SHA256 `cacd3c56e96233e458c92aeba56d50eb5d316276b59084c859a98a31afd482ec`. Verified manifest commit and SHA256 of recovered enhancements.py and evaluator against native artifact.

## Diagnosis

Only greek_closing_source_projection_preserved was false in the long Greek case's 27 checks. The saved actual output correctly replaced the raw model's standalone “Συνάντηση 3 Νοεμβρίου 17:30.” and key point “Συνάντηση για επιβεβαίωση 3 Νοεμβρίου 17:30.” with the unique original sentence “Την ίδια ώρα επιβεβαιώθηκε η αίθουσα ανάγνωσης του συλλόγου για τις 3 Νοεμβρίου στις 17:30.” The independent observer still expected untouched raw model prose before the already checked closing and earlier source excerpts.

This candidate independently reconstructs the narrow documented correction using sentence boundaries, calendar token matching and explicit ambiguity guards, not the production repair function or saved output as an oracle. It compares all key points for recognized schedule claims, requires the full expected saved prose and preserves the existing source coverage, synthesis input, excerpt and limit checks. No application production source, model configuration, prompt, source corpus, acceptance criterion or runtime cap changes.

## Verified locally

- Recovered actual complete native report: parent observer rejects the saved output; candidate accepts it. Four actual tampering controls (fabricated completed event, wrong schedule point, changed timestamp and invented confirmation) rejected.
- Exact production pipeline replay: all 33 captured requests including control calls, request bodies and timeouts matched; replayed actual responses produce the identical saved summary. Source coverage and synthesis inputs pass; the independent candidate observer accepts it. This is replay, not fresh inference.
- 55 focused tests passed, including 11 additional independent-observer checks (actual raw result, same-day ambiguity and date variants, source-binding negatives and output mutation controls).
- 681 summary-related tests passed, one skipped, 12 subtests passed. Local tested Git blob identities: evaluator `9e8153e5b0c02131022663ac71ec90ea708ec005`; tests `d8c05d3bfa8ad4df9e4ea5093b58015d1f780197`.

## Limitations

The actual parent native run remains recorded as failed; do not retroactively label it successful. Correcting a false structural rejection is not semantic approval. The generated Greek prose still omits important distinctions between pending responses and refusal, although saved points include separate counts and the closing source excerpt explicitly limits permission. The source at 765.5s additionally says silence was not consent and the pending cases were not final refusals. Broader generated-language quality, provider access, acoustic timing, speaker accuracy and whole-machine resource qualification remain open. Direct local Git access failed DNS; connector publication uses exact blob and expected-head checks. No fresh native inference was performed locally; do not dispatch a redundant hosted run solely to replay this artifact. Version 0.3.0, unchanged release gates.
