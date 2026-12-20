# Native recovery JSON delimiter trial — 20 December 2026

Exact parent: `4292107964e5327707ccbfa0a7491f063f792c2b`. Source archive artifact 17335477457 outer SHA-256 87be163faf975ce12c11b0eb2ba977836bd701bb5b4c78f0170360a7ccaec7aa; manifest-bound inner SHA-256 77e4a8ec3c73cb1f801428aef681555d1839c72d36b1ecad6ab06a58c9ae00ff verified.

## Actual failure

[Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50552832863) translation artifact 17336168845 SHA-256 b26df633122435a3f2bf8b8302b94e819d64e4d8b09f4893909b70fb99265449 verified. 9 pass, 2 review, 1 error; no semantic approval. Long English-to-Greek opening paragraph contained red instead of yellow label. The actual four-sentence recovery generated English with a spurious 1:17, raw quote followed by JSON-invalid commentary, repetitive explanations and length stop at 848 tokens. The exact initial response and commentary prefix are in the new test and were checked against archive bytes.

The native pattern's negated classes can match literal quotes and backslashes as string characters. A synthetic Greek completion appended to the captured commentary prefix matches the old regex, despite the intended structured delimiter boundary. This is a plausible schema-to-grammar failure mechanism, not a proven native converter diagnosis. Related upstream limitations: https://github.com/ggml-org/llama.cpp/issues/30749 and https://github.com/ggml-org/llama.cpp/issues/27580. The candidate excludes raw quote/backslash in the native character classes only for already unquoted framed prose without source backslashes. The independent decoded-text pattern, numeric/role guards, four-entry count, source input, retry count, model, 848-token budget in this case and 240-second deadline remain unchanged. No translation is synthesized or repaired by the validator.

## Local verification

* New focused regression fails on parent, passes on candidate. Witness is synthetic, not a new inference result.
* 71 focused regressions passed; expanded translation/dense/source-binding suite 1493 passed. After source-binding refresh, 48 targeted regression and speaker-plan tests passed. These suites overlap; do not add counts.
* Both current speaker plan bindings refreshed for enhancements.py only.
* Existing one-case native workflow branch trigger extended to a separate review branch; no full hosted QA rerun requested.
* Actual model inference is still required to establish native behavior and semantic quality. Local native dependencies unavailable; Git transport DNS failed. No release gate closed.

## Other recovered exact-parent results

Platform, source archive installation, real file upload, browser, speaker workflow succeeded. Both live-source jobs failed. Independently verified provider artifact 17335836777 SHA-256 034cb4ebdc222e182c6b714a334ca33857b9d4b78337a55f8e784d43d62e399c: Dailymotion and silence/noise passed; all 28 fixed late-dialogue checks including four anchors passed under restored ordinary decoder policy. Broader provider access and recognition accuracy remain open.

Verified long Greek summary artifact 17337083753 SHA-256 df5f05047c9cfe23c315ccffbfcadce1ce424dd52665e0eebd9c03006e2048cd: 22 inference and 11 control requests, 1672.557 seconds. The existing permission guard rejected unrestricted-use wording; original transcript and exports preserved. Other summary shard passed; aggregate corpus still failed. Do not equate structure with meaning. Whole-machine modest-resource and full long ASR qualification remain open. Version stays 0.3.0.
