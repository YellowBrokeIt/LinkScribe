# Exact-source Greek compact-map recovery — 1 December 2026

Parent: `3cccabbee5a1989293ca243e67d00e5d57b5a951`. Draft PR #2. Version stays 0.3.0; no release acceptance gate is closed.

## Actual parent evidence

[Independent QA 46615709352](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46615709352), job 142532706588, completed with failure. Downloaded language artifact 15470604683, ZIP SHA-256 `d3f5545582d67a51446cfc89d354ea687f5e0871b79bcaf5f698cddafab42b6e`, matches the actual upload log. Translation: 6 automatic passes, 3 review flags, 3 errors. Summary: 5/6 structural passes; long Greek failed. The protected-reference retry actually returned the exact marker [[LSREF_A]], restored B-19 and completed the long Greek-to-English translation with review flags (Eleni and Thursday). This demonstrates marker compliance on that request, not translation fidelity.

In the actual long Greek summary, the first map exhausted all 384 intermediate generation tokens. Its compact retry returned a generic task heading “Σύμπτυξη απόσπασματος” as notes and a cut-off title. The second map returned a 220-character note ending “Θα κατεγραφούν χωριστά οι”; the existing truncation guard stopped the summary. All source/persistence and export protections stayed in place. Exact-parent platform, browser, candidate installation, independent Python suites and real upload jobs passed; no semantic approval.

## Alternative implementation

After the existing single Greek intermediate length recovery, eligible map requests constrain the notes schema to an enum of exact source excerpts: one complete punctuation-bounded sentence, or two consecutive sentences within the same original segment. No cut-to-fit extraction, rewriting, invented timestamp or reassignment of speakers. All original map text still reaches the model unchanged. Choices carry the original timestamp and speaker annotation. The existing note cap of 220 characters, title cap of 60, generation cap of 384, source-message cap of 3200 UTF-8 bytes and single retry budget are unchanged. The additional enum is bounded to 2–24 entries and 3200 UTF-8 bytes in unescaped JSON; if the full set of single sentences cannot fit or any part is split, use the existing free-text fallback. Optional adjacent pairs are included only when the combined set fits. Reduction and final synthesis remain unchanged. Reject any response whose notes are not an exact member, even if the runtime ignores the schema. The evaluator independently reconstructs the enum, checks the exact request and membership, and retains full source/phase/synthesis checks.

This is extractive intermediate evidence, not proof of adequate fact selection. Punctuation is heuristic, long sentences may be ineligible, the model may choose an unimportant sentence or invent a title, and one or two sentences may miss important facts. The schema adds bounded overhead and model grammar support, actual latency, resource fit, Greek meaning and final quality must be measured. No threshold, corpus, advertised feature, model, provider restriction or fallback quality requirement was changed.

## Local verification

Recovered parent archive 15470366728, outer SHA-256 `60c76438d8325b53b35c81c6e1c90dddf93d5cab3801fb64622940aa80a35b75`; inner candidate ZIP SHA-256 `6391fd35eb6d4d0dd5430eebb9b49af71c4a4b06d65ae42b630b8dfd13621fff` matches its exact-commit manifest. 614 selected translation/summary/lifecycle/configuration tests passed, including 12 new controls. All 11 exposed long Greek maps eligible (4–13 choices each). Actual first request reproduced byte-for-byte at the parsed request level, actual length-failure response replayed, then synthetic selected excerpts and final response used for full structural replay. All original source requests, exact synthesis-input reconstruction, source chapter starts and source immutability passed. 12 map requests including the one failed attempt, one synthesis; no extra inference or actual local model execution. Maximum enum was 3192 unescaped UTF-8 JSON bytes; maximum serialized schema in the replay was 8316 bytes using Python's default ASCII escaping. The retained bad note was rejected by the new member validation. Tests independently reject altered grammar, changed source, invented excerpts and changed speakers; split/oversize controls preserve the fallback. Syntax checked. Local Ollama is unavailable.

Exact locally tested Git blobs:
- enhancements.py: 8e320387816ae083b2f430d47cdced56caa6afe4
- tests/evaluate_summary_quality.py: 011acaf067a1e40d0d94a958a879d246c50e67dc
- tests/test_greek_summary_extractive_recovery.py: efffc93089dc4da115df7333878492cdd3a357cc

New exact-head hosted tests and actual model evaluation remain required. Do not equate replay with inference or semantic acceptance. No manual redundant hosted runs dispatched.
