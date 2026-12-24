# Bounded original source qualifications — 2026-12-05

Parent: 6c3e4bac89bc88186487ca3dc4df51de462bd984. Branch feature/linkscribe-v03-reliability; draft PR #2. Version 0.3.0; release gates unchanged.

## Exact-parent actual results

[Independent QA 47438079994](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47438079994) passed Python 3.11/3.13 API, fresh Linux installation, actual upload/PyAV/Whisper/SQLite/export, Ollama translation and summary execution. [Platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47438079991), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47438079921) and [candidate archive/install](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47438079886) passed; PR platform 47438089059 also passed.

Actual summary: all six structural cases passed. Long Greek finished in 532.153 s (previous 909.518 s failed), long English 121.563 s, direct Greek 114.046 and 124.855 s, direct English 32.322 and 29.456 s. These are separate hosted runs, not a controlled benchmark. [Actual summary job](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47438079994/job/145408853518) and artifact 15896956377 retained. Translation: 12 completed, 7 automatic passes, 5 review, zero errors; meaning unapproved. [Actual translation job](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47438079994/job/145408853625) and artifact 15897566140.

The actual long Greek summary states that the reading room "έγινε στις 3 Νοεμβρίου στις 17:30", conflating a confirmed reservation with a completed presentation. The selected source note retained the date but omitted the same speaker's explicit qualification: "Η κράτηση του χώρου δεν σήμαινε ότι είχε ήδη γίνει η παρουσίαση ή ότι είχαν επιβεβαιωθεί οι τρεις επιπλέον εθελοντές." Earlier reduction also discarded the EUR215 limit, pending/refused counts were lost, and final permission scope was omitted. The result is a semantic failure despite a structural pass. The actual model was qwen3:4b digest 359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7, Ollama 0.40.12, four threads.

Direct Git DNS unavailable; recovered exact parent source archive artifact 15894754428. Outer SHA256 eb840231e268777c87b5f6efacd9d964e9bd3cded1001cc9f5fff480a4e80a38, inner 52f2decd3104dbfdc626cce860ee2d56c57b40ebafbc90591534ab43491b6b71. Manifest commit and three modified parent Git blob identities match. Summary ZIP SHA256 608f7b51c879962d76f6604669dfe62b2a48f994412f15924c07df555d7bc7a7, raw report 8f2e6b191b8225384407904d50e7d5cd2396f2bc8348060ffcf6d9c9beaebde4. Translation ZIP SHA256 88f48d0b8c3d6315d0370568e3296413d8c8ffc81de02eec9c651f39e4098a01, raw report a20586f6cb02e43d04736a58573b69979fd1173a2d2e412473f6f0383fabc49c.

## Implementation and local evidence

When the existing full closing-source append cannot fit, compact Greek synthesis uses spare bytes for at most one exact later declarative negation from the same complete, uniquely bound, unquoted segment as a surviving extractive note. Newest eligible selection first; retain all previous notes, source order and speaker association. Exclude ambiguous duplicate notes/occurrences, quotes, incomplete sentences and already present content. The actual source sentence is labelled rather than synthesized. No additional inference, changed model/schema/prompt/deadline/token limit, or relaxed release gate. Independent QA reconstructs the permitted supplementary text and rejects removal, substitution or truncation. One previous synthetic replay assertion was updated to check the exact new supplement while retaining its original note assertions.

New controls 13/13 passed (parent 0/13, one end-to-end regression and 12 controls for the absent helper). Targeted 15 passed. Selected suite: 938 passed in 4.56 s, command:

    python -m pytest -q tests/test_*translation*.py tests/test_*summary*.py tests/test_greek_compact_synthesis.py tests/test_spent_retry*.py tests/test_isolated_*.py --disable-warnings

Offline replay using all actual parent transport responses: 43/43 requests exact for parent, 42/43 exact for candidate (all timeouts and generation options equal); only the long Greek final user content changes, 2958 to 3196 UTF-8 bytes under unchanged 3200 cap. Parent input SHA256 613f2b49468e1fdedf4fcefcbe871df3100ecd29ef4b9ad6af4b149a96902b9c; candidate 3cdfc5e59a402d6d69fdce803170d0d3cd1494da2fd5e69dc49a3e45fb578ee6. Removing the one labelled sentence reconstructs the parent exactly. All 11 chapters and original notes preserved. Actual previous outputs replayed identically; the changed final request is counterfactual, not new model inference. New regression independently reconstructs actual reduction inputs and uses a clearly synthetic final reply. All source/phase and synthesis input observer checks passed.

Tested blob identities:
- enhancements.py: bcb2fba714b09b402e440ac9b2105518cd31e604
- tests/evaluate_summary_quality.py: 78d7d86be208541649c7b9ca230d567c9aef01fd
- tests/test_greek_summary_targeted_reduction.py: 44181fefab363127cdf6e830758ec7b10992aadb
- tests/test_greek_summary_source_qualifications.py: c66c69a565a4914ad9fcd9a5d40bc2b1056348d4

## Limitations and next work

Conservative one-sentence supplementation may add a less important qualification or require missing context. Sentence boundaries are heuristic; no semantic validator or coverage guarantee. The 3196-byte input may slow the final inference. Fresh model quality/latency remains unverified. The long Greek source still loses other material facts (especially counts, specific permissions and payment/volunteer status); the next work must prioritize broader fact coverage over repeated structural passes. Actual translation still has wrong names (Nick, Elena) and corrupt consent and recording language. Permitted provider access, broader acoustic checks and whole-machine resource fit remain open. No manual redundant hosted dispatch; no release or gate closure.
