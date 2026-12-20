# Late permission-recovery source echo — 20 December 2026

Exact development parent: 6d05a999326e0f8853d86f8304adc3c2e786990f.
The draft PR and stable branch have not been moved. The isolated candidate
changes only a narrow English-to-Greek dense permission recovery, its tests,
and the two speaker source bindings.

## Actual failure and source identities

- Independent QA [50601483521](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50601483521), translation job 156137768554, artifact 17356841782. Downloaded ZIP SHA-256 `2f58c4ee895fee974a21c042bd34d5e3b9897a6b6ed35a13839e74975ad05bd4`; extracted translation-evaluation.json SHA-256 `85b8105aa8452522efcb7a54889f386e99af2c09fd5802b32e6febe7c72cc683`. Exact parent source archive 17356335518, inner SHA-256 `bd7389e3fd888e0d4c555f6c4878b4a7d24de2c5db007f61e4ccfb79d2380770` matches its manifest.
- Real translation: 8 automatic passes, 3 reviews, 1 error; 12/12 executed, semantic quality unreviewed. The long English-to-Greek paragraph at the beginning no longer required recovery in this run; its raw output still has serious mistranslations (counted rendered as speech, consent as lost permission). The late permission paragraph lost the requested/granted contrast. The one available recovery returned four strings, each containing the entire original English sentence twice (including JSON id/text) and an arrow before Greek text. Native normal stop at 584 tokens in 97.638s. Parent rejected the duplicated numeric values; no incorrect output was saved as a completed translation.
- Parent native request fingerprint (canonical JSON SHA-256) `a9dfc3a02d6d24d5eb68215d0bc0412ea7ad409bf62aff4af16f7c4c39f8c0d5`.

## Correction and verification

For permission frames whose complete sentences all open with ordinary
English grammatical words followed by lowercase text, require Greek at the
first lexical position while allowing a numeric or punctuation prefix. Keep
the previous grammar for potentially untranslated leading names and other
frames. Add a request-local instruction forbidding input echo and JSON id/text
commentary. Both native pattern and decoded validation enforce the new prefix.
The 904-token budget, 240-second deadline, single shared retry, model and
original semantic validators are unchanged.

Replayed all 12 captured transport events from the exact parent artifact:
parent matches every request and reproduces the numeric rejection. Candidate
matches every request after removing only the new hint and restoring the
original prefix pattern in event 11. Old pattern admits all four recorded
echoes; new pattern rejects all four, and decoded validation rejects the
captured recovery. Replacing only the last response with the corpus reference
sentences in a separate synthetic test reached the next source paragraph.
No native candidate inference or semantic approval is claimed.

New maintained regression: parent 0/2, candidate 2/2 (synthetic surrounding
responses, actual bad initial/echoed entry, exact parent request fingerprint).
The initial test was incorrectly targeting the separate already-spent retry
path; this was diagnosed from the actual stack trace and corrected. Focused
selection 88/88, wider translation/dense selection 1546/1546 in 20.62s.
Speaker source-binding refresh and hosted-plan controls 47/47, with both plans
changed only at enhancements.py SHA-256.

Published source SHA-256 `5c656bf6e37261aea96d4006af76ba67ebef656b57cde3c0afa6782619a72cdd`.
Local/remote blob checks: enhancements.py 3adc2cfd7a3a736aa54b6a34661d0489c1315d6b;
test  d0b7827f4637e1cc49b93f07cc2360f2853faa6a; two speaker plans
3708c54930756269523e45c797384ce2919af0fa and e27f02752797bf541374cb5c824c9eeec3f74a2f.

## New actual integrated summary results

Exact parent platform, browser, speaker and candidate installation workflows
completed successfully. Independent fresh Linux, both API versions and real
upload passed. Combined summaries 5/6 structural: long Greek archive
completed 764.413s, up from prior failure, with 54/72 presentation-specific
selection, 6 refused, 12 pending and 3 November 17:30 in saved output/source
excerpts. Inspecting its actual artifact 17357366289 shows that the criticized
training quotation and private contact details are not covered; the estimate
is described as initial but its unaccepted status is not explicit. The final
schedule is accurately included in the verbatim excerpts, not a general
semantic pass. The direct Greek quotation case still failed: 865 characters
against unchanged 644 ceiling (artifact 17355529645). Original transcript and
ordinary exports preserved.

Next: target native recovery in isolation against this exact captured input,
then assess grammar/meaning before promotion; avoid repeating the full
language evaluation unnecessarily. Provider accessibility, full two-hour
transcription and whole-machine resource qualification remain unresolved.
Version 0.3.0; no gate changed or closed. Direct Git DNS unavailable; connector
publication on isolated branch succeeded with expected-head checks.
