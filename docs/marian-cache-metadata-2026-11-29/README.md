# Marian cache metadata recovery — 2026-11-29

Parent: f8e4115ad91e9c31a64fe8c2b111cc2933f21368; draft PR #2. Read V1-RELEASE-GATES.md and the latest upload-storage-http-contract record before changes. The parent [hosted workflow](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46241984532) completed successfully.

Seven local filesystem reproductions: a files array causes AttributeError, excessive nesting causes RecursionError, and missing/malformed digests, boolean/float byte sizes and duplicate keys are incorrectly accepted by the lightweight cache inspection. The new validation rejects these as damaged and supplies the existing direction-specific repair command. It does not rewrite damaged caches or affect the other translation direction. Full startup still verifies the actual weight checksums; lightweight diagnostics still do not read weight bytes.

Local Python 3.13.5 / pytest 9.0.2: 7 failed, 1 passed (0.11s) before; 8 passed (0.06s) after. Tests use actual files and the exact module prefix through cache_status; no full ML import or inference. Git blob of tested baseline prefix: 62bc2d3e15e03dc8f584853aad044143bcecda92; fixed prefix: 9afb3857307046c6486aab8fa56064f46908e45f; test: 563538b4a77b7cc673fd4ef41b67ca23f5e0cc5d. The full changed module blob is c484563afd1bc3ccda3ef4ac57d9e3170e61be52; the rest of the module is unchanged. Both prefix and test hashes were independently matched before publishing.

No actual translation quality, native resource use, model installation or provider gate is approved here. Hosted verification of the new checkpoint remains pending. Version 0.3.0 and acceptance gates unchanged.
