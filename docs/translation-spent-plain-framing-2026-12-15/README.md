# Bounded sentence framing for spent-retry dense English prose — 2026-12-15

## Observed exact-parent evidence

Parent `f27b2dcdd8ebbe93739810585b62ba278090d91e`, draft PR #2. The hosted [independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49437638844) completed; API suites (Python 3.11 and 3.13), fresh Linux installation and real upload/transcription passed. Translation failed: 9 automatic passes, 2 review flags, 1 error, 12/12 cases attempted. Both summary suites passed structurally, all six cases, with source/storage/export/reload checks. This is not semantic approval. The separate [platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49437638868), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49437638908) and [candidate archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49437638839) workflows passed. The previous runtime download reset did not recur; no evidence that a retry was required this time.

The actual translation artifact 16833670843 contains long-en-el-community-archive. The second paragraph's clipped response consumed the one shared retry. The later local-processing paragraph had 389 source bytes and a word-internal apostrophe and semicolon. Its single unframed entry ran for 240.004 seconds, reaching 1,440 generated tokens in the Ollama log before cancellation. It produced no recoverable response body; the original transcript was retained. The six earlier native inference replies are retained verbatim in tests/fixtures/spent_plain_paragraph_timeout.json. Their poor Greek is not an approved translation.

Artifact SHA-256:
- Translation ZIP: 5c01db2bc9eee1f4f5f946d10ea711b0fa5152250b448104719ed5344766c299
- Translation evaluation JSON: c27e2476c64d4f5424ef36f6cbfc3be226d4499e24c58d7976e8f3f847cb2815
- Summary ZIP 16831933497: f7bc2c7524ae33ea015d9feb5fe7e7895813f5dadeaeded8171081967090656b
- Summary evaluation JSON: e42ee59f5dd3bb7db6958203f19181e441507fcb27638e1f0c93ded7103b2dd5
- Long Greek summary ZIP 16834661124: 348ad3905d25779df9dd71bd4d21b06d840cdb7ac813b4fc40638df0ca369da0
- Long Greek summary JSON: 43de4e0c7f3523a34445cbf34d1ac47ca5ac896edcf2107c77c5b56adbc26a51

## Candidate

Extend the existing one-request sentence framing to eligible dense English-to-Greek paragraphs only after the shared retry has already been used, preserving the existing dedicated publication and protected-reference routes. Word-internal English apostrophes and semicolons are admitted as internal punctuation; actual quotations, questions, ellipses, ambiguous abbreviation boundaries, digit-bearing text, opaque reference codes and bracket markers remain outside the new route. All original source characters and separators remain unchanged. The model sees the complete paragraph as ordered sentences in one request. Existing full-stop schema, cardinality, per-sentence validation and full-paragraph validation remain. No extra inference calls. For the new route only, the output token ceiling is min(2048, max(768, 2 * UTF-8 source bytes + 128)); 906 for the observed paragraph. This is empirical headroom, not a latency or tokenization guarantee; existing length-stop rejection is retained. The original source and metadata are not modified.

## Local verification

Direct Git access was DNS-blocked. Recovered exact source archive 16832411213, manifest and ZIP comment identify the parent, SHA-256 42efc0d6c8472eb4f77bbfb32bfecb8100987793e3bbe1bca73b94d9082c1721 verified. Parent enhancements.py Git blob 995fe00f8df0f0a36aa89a72abfda261ded23d9b matches connector. Python 3.13.5, pytest 9.0.2.
- New controls: parent 6/19 (the main replay reproduced deadline; twelve helper-scope controls fail because helper absent), candidate 19/19.
- Full maintained translation test selection: 1236 passed in 9.84s. The previously failing synthetic surplus-number fixture was updated to supply one reference per framed sentence with strict count matching; its request-count, source and numeric assertions remain.
- Focused new and surplus-number suite: 31 passed in 0.54s.
- Tested blob hashes: enhancements.py 795430bb6af2ad7693bff3477587dc0ef6abb30a; tests/test_translation_surplus_number_recovery.py c155438c1b9334d1efb8b375414bf4e6bf2dbdd8; tests/test_translation_spent_plain_paragraph.py fb155c5e95a8c108e61170110a3437911dedb48a; tests/fixtures/spent_plain_paragraph_timeout.json e1b6417e39dd9efb0a8a6873879b4c3ee774b76b.

The successful last reply is synthetic, not fresh inference. No new native accuracy, full application run or whole-machine resource qualification is claimed. No version, default model, provider rules or acceptance gate changed.

## Independent inspection of parent summary outputs

All six structurally passed. The Greek quotation/correction case (118.864s) correctly treats the cancellation text as an obsolete sample, distinguishes two confirmed meetings from the third pending one, keeps room B and does not invent an online decision. It does not explicitly identify B as the first meeting or mention the old room-A poster; grammar is imperfect. Long Greek (1113.083s) preserved the selected source excerpts and permission/volunteer counts in those excerpts, but generated prose is ungrammatical and omits the 24 duplicate copies and other source facts. The long English summary omits the €146.20 estimate and the recording-permission limitation, among other omissions. Structural completion is not acceptance.

Next: inspect exact candidate native inference and pursue general language quality rather than treating isolated reference replays as semantic validation; provider and whole-machine gates remain open.
