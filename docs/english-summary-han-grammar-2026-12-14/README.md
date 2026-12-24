# Source-scoped Han grammar for English structured notes — 14 December 2026

Exact feature parent acc634a3cf30123ff7a2a5af10511d6adb5fa404, with the already staged owned-WAV QA correction 0dfe0b31d03d11c3853e4c6153ad3315a075e131 as the immediate parent. No acceptance or version changes.

## Native results and diagnosis

[Independent QA 49360060115](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49360060115): actual audio upload/PyAV/Whisper/SQLite/exports, Python 3.11/3.13 and fresh Linux passed. Platform, Chromium and candidate archive workflows also passed. Translation 9 automatic passes, one review and two errors: Bitcoin amount recovery generated a departure instead of a transfer, and long English-to-Greek ended with clipped/editorial text. Long Greek summary structurally passed in 1113.785 s; combined summary gate failed 5/6. Long English failed after 47.779 s: actual regular map reply hit the unfinished 420-character ceiling; its existing one structured retry emitted “for额外.” and was rejected by the source-local script guard, without consuming the bad note. No third request is added. Neither structural passes nor this correction establish faithful meaning.

Artifact 16794693828 ZIP SHA256 b1cdb14f54223c366c47a8420e9e6f1d93a2837b5c347053431941e6aa7c40a5; summary-evaluation.json SHA256 60206e52c7117cd926979f6d4228eba51c0ae356060ecac7240f4336a0f8d42d. Exact two map request digests and raw parsed reply fields are embedded in the regression. Candidate source archive artifact 16793242903 ZIP SHA256 a33b91e9949368780a624e33786065532fe97f5c243c49a44332a1b4c9e59eb7, manifest names acc634a and the contained source ZIP SHA256 4c25234698f92dd7b9fe65472491602cb61012a85b015ebdc97f4e9791436c0d. The staged workflow/test were applied locally and matched their Git blob hashes.

## Change and verification

In existing English structured-map/reduction fact mode, exclude the three BMP Han ideograph ranges (Extension A, Unified Ideographs and Compatibility Ideographs) in the native note-item regex only when those ranges are absent from NFKC-normalized request text. Leave the prior grammar when present (including names and compatibility ideographs). The complete-source, independent script guard still rejects unknown foreign runs even if the native runtime ignores its grammar. Existing punctuation, 138-character capacity, 384-token limit, 240-second request timeout, model, number of requests, source, output schema and chapter times remain unchanged. Other scripts and malformed English remain possible; there is no semantic approval. No supplementary-Han generation constraint claimed.

The QA evaluator independently reconstructs the scoped grammar from actual request text; exact historical request replay tests normalize only the intentional schema change before matching historical hashes. New tests: 0/11 parent (10 missing new argument; actual replay proves the old regex admitted the bad response), 11/11 candidate. Actual two inference events replayed with identical requests except the intentional pattern, plus unload; replay still rejects the captured invalid output if the runtime ignores grammar. Python-regex and synthetic legitimate-source tests are not a native grammar/inference benchmark. Combined selected local summary/Greek/QA workflow tests: 503 passed, 12 subtests passed. The staged WAV test also passed 4/4 locally and exact workflow/test blob hashes matched. Full local application and fresh model inference unavailable here (yt_dlp, av, faster_whisper and Ollama absent; direct GitHub DNS unavailable; connector artifact retrieval worked). No redundant manual hosted dispatch.

Tested Git blobs:
- enhancements.py e0199c4a66669dc09612e93f1047882bc8483450
- tests/evaluate_summary_quality.py f0f45c8a65827dc7b5563123c49886e3a59f8898
- tests/test_english_summary_fact_ending.py da7b4c1bd0672cf1eee817e0f65f906ef6236027
- tests/test_english_summary_fact_saturation.py 883928574f85f484ee8057d23a4a9e34c1bee28e
- tests/test_english_summary_han_grammar.py 291be07b9dc1d7c5412521cd81e8ffb78225c644

Next: verify actual native grammar behavior and all hosted gates, investigate the clipped long translation and transfer recovery, and continue whole-machine resource qualification. No gate closed.
