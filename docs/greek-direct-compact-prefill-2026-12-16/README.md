# Isolated compact direct Greek summary prefill — 2026-12-16

Parent and draft PR #2 head: b656a553bed939c59d640229550f9dcf38001d48. Stable master: 71812b370eeb49774a465331290442a817eeb49a. Version 0.3.0. All acceptance gates remain unchanged.

## Actual failure

[Independent QA 49752105920](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49752105920) passed Python 3.11/3.13 API, actual speech/upload, fresh Linux and long Greek summary. The translation job 153266958660 failed (8 automatic pass, 2 review, 2 error, no semantic approval). The summary job 153266958748 failed one of its five cases; combined coverage failed. Platform 49752105918 and 49752116144, browser 49752106034 and candidate archive 49752106088 passed.

Actual summary artifact 16978041624 ZIP SHA256 9764512d0e607a48c1e717539f7bde316250a8c9f56fbe18a94bea7519e321fd; summary-evaluation.json SHA256 640c4177d11b51858ab2a0b0153d58f9948da12b656dd8f3103ca72e747255f3. The quotation/correction response joined five sentences into 665 characters, exceeding the unchanged 644-character ceiling. One inference consumed 168.408 seconds (72.738s prefill, 91.654s generation, 4.006s load); prompt 1686 tokens, generation 661 tokens. Original transcript persisted with an explicit summary warning, no saved summary. The workshop case passed structurally (598 raw joined, 645 projected) but omitted material details and is not approved semantically. The quotation reply repeated room and meeting facts and omitted explicit no-cancellation status; it also contains malformed Greek. Removing arbitrary sentences or accepting a longer summary would not be a valid fix.

## Isolated experiment

Test a concise English system instruction requiring Greek output, first prioritizing final decisions and corrections and combining each related fact once. Preserve all original source text, speaker labels, 60% word/character target, 75% character admission ceiling, sentence count/schema, decoding options, timeout, model digest, runtime, independent evaluator, original application and storage/export path. The probe temporarily substitutes only the direct prompt builder inside a dedicated process; it never changes the production defaults or other routes. It binds the frozen exposed corpus hash, exact Ollama 0.40.12 and Qwen3 4B model digest and four-thread settings, records its own source hash and restores the original builder in a finally block. Both original development cases are exercised in one focused hosted job, with complete actual response and application persistence evidence retained. No duplicate full CI run or provider bypass.

## Local verification

Exact source archive artifact 16975849117 inner ZIP SHA256 9c9855cc6a7cbc4dbf758fb0b71ab3a5c898e08b30c191badbcb95e874689e8c matches manifest for parent. Actual evaluator enhancements.py SHA256 ab847a9e0b17702417d868e3e3ab05db1ae0e964d8ee3e01fb89f4a2e6ba5e51 and evaluator b35d4aed9690de890f82430ecfa9870734224c9f10cf60c409e76c18ba334440 match extracted source. Direct Git transport fails DNS; local Ollama and media model dependencies unavailable.

8/8 captured request/unload events replayed exactly for parent and candidate except the two intended system messages. Prompt UTF-8 bytes: workshop 1777 -> 985 (44.6% smaller); quotation 1777 -> 934 (47.4% smaller). Parent and candidate replay reproduce identical saved workshop summary and reject the oversized quotation result; no actual new inference or claimed speed/accuracy improvement. 9 new focused tests, 125 combined targeted tests and 800 selected summary/Greek tests + 12 subtests passed (overlapping, not additive); workflow parsed successfully. Locally tested blobs: probe 44ead4fddf3b804fa48cc3b9d23f6f68f092e04b; tests 9630f919bbf31436ceff1d01b79e6db0d1e573a1; workflow ff41a79e69f77ce72f5f276aef1b12fb8e4b0105.

Trial may fail to condense, omit important facts or produce incorrect Greek; token and latency changes are unmeasured. Use actual focused results and independent meaning review before any production integration. Broader bilingual accuracy, providers, speakers and whole-machine 7.3 GiB resource qualification remain unresolved. No release gate closed or weakened.
