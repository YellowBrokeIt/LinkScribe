# Duplicate satoshi contrast recovery — 14 December 2026

Exact parent 7d36b98cffe7ab8b37b289dc768ab1c3d9bf2eb9, draft PR #2. Source archive artifact 16772306234 recovered; manifest commit and inner ZIP SHA256 105cb8ed2879c95a13d0b263d6f1b5d4baf7a04a6de64cfa7842b1bee63eb80a verified. Parent enhancements.py Git blob cdca6433cfff044398171e3ce333f03d4a3e8ea6 and SHA256 f1ae0d7b74236e95c25e97f39d1e8f6a5393cf1e0a5ff9d7cac056d6314d5ea3 match the native evaluation source fingerprint.

## Actual exact-parent failures

[Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49321842946): both Python regression jobs, fresh Linux and actual audio upload passed; [platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49321842869), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49321842864) and [candidate archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49321843221) passed. Native translation 9 automatic passes, one review, two errors. Actual artifact 16773959405, ZIP SHA256 49312a79919999a6caa06f37edfac1554d99ad0063ef54b1d76d47a692ca32db. The Bitcoin response duplicated the 5000/500 sats contrast, called the transfer a departure and clipped one satoshi unit. The numeric guard correctly rejected it before any recovery. The long English-to-Greek framed request returned a clipped sentence plus English editorial annotation despite the full-stop schema, and was rejected. The grammar did not prevent that failure.

Actual summary artifact 16771943684 (ZIP SHA256 ba207fd6f2d70456af07f36d9f8844f8e1f63b45bf7e9ab44387fd5991577ca2): both direct Greek cases structurally passed. Long English map note hit the existing regular prose cutoff; the bounded fact-mode recovery introduced Chinese characters in one note and was correctly rejected by the writing-system guard. No saved summary or chapters for that case; original transcript, exports and durable warning verified in report. Long Greek structural pass in 1117.48 seconds per actual job log, overall 5/6 summary structural. No semantic approval.

## Candidate

Reuse the existing single shared retry when exactly two distinct positive explicit satoshi amounts each recur once, all source numeric values and financial bindings are retained, and one surplus unit is explicitly clipped to s at a sentence boundary. Only one affected complete entry and admitted neighbors qualify. No arbitrary numeric repair or deletion of generated sentences. Use the existing reversible financial marker ledger in the retry, preserving the original values and units, and explicitly instruct against appending a correction. The recovered text must pass existing strict marker occurrence/order, numeric/unit, meaning-conflict and other validators. The original source is unchanged. No extra inference on successful replies, no expanded shared retry limit, no changed models or acceptance criteria.

Local exact-source tests: new suite 14/14, parent 6/14 (8 failures, including the reproduced native rejection); 57 combined focused tests and 1239 selected translation/Ollama regression tests passed. Actual first reply verified byte-for-text against artifact; corrected marker reply is synthetic. No fresh native inference, semantic approval or whole-machine resource qualification. No manually dispatched hosted run. Version 0.3.0; no gate closed.

Tested Git blobs:
- enhancements.py a2a6b98e87c9772dfe6312f90bd347bc54508976
- tests/test_translation_duplicate_satoshi_contrast.py 32d0ab9ecc68c0537b465eb148a2adac1daf6b4e
