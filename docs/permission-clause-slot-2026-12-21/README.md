# Permission-clause source-slot trial — 21 December 2026

Feature/PR #2 remains at 2cc266c; stable 71812b3. Experimental parent 10c6c00
is not promoted. Actual scoped [run 50779733856](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50779733856)
at 46bd40b completed the selected archive case with an error after 532.687 s,
8 inference requests and 4 control requests. Artifact 17428799179 ZIP SHA256
9479d69516950cb80bdd350a1b3f7a5d070d3f6bac0e44e79e51e2296519a27f matched the job
log; the report binds enhancements.py SHA256
72ffe1a08657abfc75496492b3ab48a2b3ac4eb80aad781a407ff81f75825dc9 (also verified
against reconstructed local parent). The model was qwen3:4b digest
359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7,
Ollama 0.40.12, four threads.

The initial count now uses μέτρησε rather than έλεγε. It still changes yellow
to red; the existing recovery corrects the color. Other actual prose contains
incorrect words and grammatical/role errors. At the final framed paragraph,
the native model returned "η άδεια έχει δοθεί ότι έχει μόνο ζητηθεί", equating
the requested/granted states despite the existing explicit contrast prompt.
The existing guard correctly rejected it, and the original source remained
unchanged; no completed translation was stored. Do not count this as an
automatic or semantic pass.

Trial: in the existing spent-retry plain-sentence frame only, protect one
narrow explicit subordinate past-perfect grant/request contrast with a
source-bound marker and deterministic bilingual glossary clause. This is
not an inferred status or a replacement of whole model output; original
source, neighboring entries, numeric/metadata checks and final validations
remain in force. Exact one-per-entry marker, Greek complementizer,
collision and duplicate checks fail closed. No extra inference call,
budget increase, threshold change, or frozen input modification. This
is a narrow development experiment, not evidence of arbitrary translation
quality; surrounding condition/action semantics still require human review.

Local source recovered from commit-bound candidate artifact 17426729019
(outer ZIP SHA256 0336ad3504e56e229f00e65dad71eab91641dd6abded7c8f44e6957f30e33bf4),
then parent delta reconstructed. Initial tests exposed an unmodified separate
recovery route and stale synthetic request harnesses; kept that separate
route unchanged, and revised only the affected harnesses to assert exact
reversible source, marker binding, unchanged request counts, projected text,
and negative cases. Final 114 focused tests passed; the broader run initially
had two stale lookup failures, corrected without changing the app.
Final command:
`PYTHONPATH=. python -m pytest -q tests/test_translation*.py tests/test_dense*.py tests/test_long_translation_paragraph_entries.py --disable-warnings`
1579 passed in 13.36 s. New success replies are synthetic; the exact prior
bad response is rejected. Native candidate inference remains unverified.
The five modified executable/test Git blob hashes match the tested local
files. Direct Git DNS failed; GitHub object publication is used instead.
No release gate is closed. Review fresh native output before any promotion,
and reject if meaning/fluency remains inadequate.
