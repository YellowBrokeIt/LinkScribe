# Compact Greek synthesis prefill experiment — 2026-12-16

Parent: 5d0f1872bc6e7ada61f0873ba06a337f60250826; draft PR #2. The exact parent candidate, platform and browser workflows 49691667385, 49691667355 and 49691667397 succeeded. Independent QA 49691667274 failed specifically at the long Greek summary and its combined-corpus gate. Python 3.11/3.13 regression, fresh Linux and actual upload jobs succeeded. No semantic approval follows from structural passes.

## Actual failure

Downloaded artifact 16953192442 (SHA-256 90f22299f1b919cdfc685da48e0beb6dd47e43b4ffeccd9a38222c6848cd1a27). summary-evaluation.json SHA-256 99959ccd08f666be5c934709cabbdd3e07069e95d817986e2c3749ae553e38e7. Source archive artifact 16950383019 (outer SHA-256 81e50de8d6f6d3deebe4a111a3d5b6f9c2d32b2755ab82ed09bc646aac026407; inner manifest SHA-256 c411a845b2f1918747c00a643b91cddd78e4f8b52f6c2be646c4f406ab5fd58e). Parent enhancements.py Git blob 629d359c9811796073d581726c213f5966e53fdf matches recovered source.

The native long Greek case preserved all original source characters, source transcript exports and fresh-process database retrieval, but produced no summary. Final synthesis request index 31 (zero-based) hit 240.003 seconds. The Ollama server logs report 2405 prompt tokens, 2048 prompt tokens processed after 102.70 seconds, and at least 540 generated tokens (4.68 tokens/s) before the request was aborted. Full case 1770.085 seconds; 22 inference and 11 control requests. Peak process RSS 4233.5 MiB against 6144 MiB, 5039 samples, observed swap zero, host capacity 16759431168 bytes. This is not a whole-machine 7.3 GiB pass. Native model qwen3:4b digest 359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7 and Ollama 0.40.12.

## Candidate

The compact final synthesis route now uses concise English instructions requiring every output field in Greek. All chronological notes, material qualifications, actor/quantity/negation, permission roles, action status, later corrections, speaker attribution, anti-invention and quoted-instruction protections remain required. This is a prefill optimization hypothesis, not a measured tokenizer or quality improvement. The ordinary Greek path, schema, output targets, source text, model, options, timeout, request limits, unload behavior, output checks, chapters, storage and release gates are unchanged. The new instruction is 873 UTF-8 bytes versus the actual parent instruction's 1883 (53.6% smaller); real token count and latency remain unmeasured.

## Local verification

Exact captured transport replay with original source segments and unchanged Qwen model/thread environment: parent 33/33 calls matched byte-equivalent request objects and deadlines and reproduced the timeout; candidate 33/33 calls matched except the final system message at index 31, reproduced timeout when supplied the actual recorded failure, and preserved source and cleanup. An additional candidate replay with an explicitly synthetic successful final response consumed 33/33 calls and returned 11 chapter entries. No new native inference or semantic pass is claimed.

50 focused tests passed; the broader selected summary/reduction/map/synthesis suites passed 621 tests and 12 subtests in 6.35s (overlapping suites, not additive). Source and test blobs from locally tested bytes: enhancements.py 95a25ac79ea825f4f2dec4931817e1024c180dc2; tests/test_greek_compact_synthesis.py deba4ea3147cc3699f2710a2a400d86c096a99bc. Prompt contract tests preserve existing requirements and bound prompt bytes; existing independent evaluator unchanged. Actual candidate model output may still be slow, grammatically incorrect, incomplete or in the wrong language. The existing script guard permits mixed Greek/Latin and is not language or semantic proof.

Next: inspect exact candidate hosted logs and full semantic output rather than blindly retrying. All v1.0 gates remain intact; no version change, release or stable merge.
