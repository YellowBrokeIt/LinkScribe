# Focused Marian alternative and Greek direct-summary trial review — 2026-12-16

Parent and draft PR #2 head: b656a553bed939c59d640229550f9dcf38001d48. Stable master: 71812b370eeb49774a465331290442a817eeb49a. Version 0.3.0. All original acceptance gates remain in force.

## Actual compact Greek trial: do not promote

The isolated [bb32fd7 run 49762776116](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49762776116) completed successfully, both direct cases structurally passed. Retained artifact 16982790127 ZIP SHA256 b9f76de72c2d704f87a625137a587f359dbeaeae632a5f98d9a297594a94ae42; extracted summary-evaluation.json SHA256 5b48839e4ac15b002b222baa84db9918b58922ec0dd8229bb1018ae8df5d3862. Source archive 16975849117 inner SHA256 9c9855cc6a7cbc4dbf758fb0b71ab3a5c898e08b30c191badbcb95e874689e8c matches parent manifest and actual source fingerprints. The actual compact requests took 116.687 s (workshop) and 123.909 s (quotation), each one inference and one unload; two-case total 243.535 s.

Full-output review: workshop returned seven strings numbered 6 through 12 (key-point indices remain 1-based). It retains the six/four/two distinction and 39.60 total-versus-unit amount, but mistranslates order as delivery, omits the supplier-dependent postponement and the entire closing turn (Peter's new check, notification and collection, explicit no cancellation). Awkward, incomplete Greek. Quotation retains obsolete quoted cancellation, two confirmed/one pending, corrected room B, unanswered online question and final no cancellation; it uses numbered, somewhat telegraphic strings and does not explicitly identify Amalia as the respondent. The main proposition distinctions are substantially better, but this is an exposed development case, not an independent semantic approval. Do not integrate the compact prompt based on two structural passes.

## Actual default translation errors and alternative

Exact parent [49752105920](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49752105920) translation artifact 16977204403 ZIP SHA256 6736925feced37e5272196649e486ec41a8df5b1a4a110f58839d7982dab9a97; extracted JSON SHA256 3499e8119da70d95b19e722b5994d388489122322e92fb7e0769b36b9bc80493. Actual source and corpus hashes match recovered archive. Eight automatic pass, two review, two errors. Object/time case's second inference copied English and changed Kostas to Kost; long archive's last recovery failed explicit requested/granted permission distinction. Both are previously exposed regressions, not holdouts.

Earlier [Marian run 48935581340](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48935581340), artifact 16600560099 (ZIP SHA256 16659fc2e51f1080b025c2c4d14c6a87dcfd440516c7ff630a893262d9a95f71), actually ran 18 development/v2 cases, neither of these two. Its recorded native peak was 531272 KiB; setup of two directions separately peaked at 1336100 KiB. This makes the existing optional backend worth testing, not approved. Use exactly the prior en-el public archive, converted model SHA256 9e3c1f85a1c3f180544d831f626dbe03f74eeb1c78089900d0ddf21fa0c5bd8f, CTranslate2 4.9.1, SentencePiece 0.2.1, four configured threads, same production translation and validator. No login, alternate model or corpus substitution.

The evaluator now requires only the selected direction's cache for an explicitly directional subset, still requires both for a bilingual selection, and releases native identity-preflight model on success/failure. This avoids an unnecessary 878830047-byte reverse-direction model download for the focused two-case trial. The native runner verifies source, corpus, exact model bytes and package versions; invokes the unmodified production path and final validator; preserves actual token responses; records evaluator peak RSS, elapsed time, strict review status and setup peak separately. 6144 MiB process measurement ceiling is not whole-machine qualification or a live hard RSS kill. Linux-only trial, no full app/ASR/browser qualification. No production code, defaults, providers, gates, frozen corpus or model settings changed.

## Local verification and publication

90 selected tests passed locally including 15 new controls (3 evaluator + 12 probe). Workflow YAML parsed; actual local native inference unavailable (no CTranslate2, no Ollama; direct Git transport DNS failure). Test stubs are confined to tests. Tested blobs:
- tests/evaluate_translation_quality.py e9a73b008fc46aa1ab7164996a1e15b7f7624302
- tests/test_translation_evaluation.py 005e3ad16bf69f3194710f7bb42d84bd375ede70
- tests/probe_marian_failed_cases.py 595cff16c25a4576e0a8d9abfeefc56f7191a504
- tests/test_marian_failed_cases_probe.py fc1160ef1c68132b2782a1d6eea10d2d531710d1
- .github/workflows/marian-failed-cases.yml e3f28b43c025a4c12a8a96920af0aa40b4b75ccc

Isolated review branch, one path-scoped hosted experiment; no redundant full CI. Native results and full-output review required before promotion. Translation/summary semantic accuracy, broader ASR/speakers, provider access, long recording and whole-machine 7.3 GiB gates remain open.
