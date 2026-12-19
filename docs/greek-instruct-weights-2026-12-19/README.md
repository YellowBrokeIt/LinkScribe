# Explicit non-thinking model weights — 19 December 2026

Exact staged parent d7740ce2a88210c20bbbf67faffda8dd61f1f57d. No production change or gate closure.

## Root cause from native evidence

Run [50453573815](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50453573815), job 155677015085, checked out the exact parent and passed 85 controls. Both raw hard-switch cases failed after 206.683 and 205.946 seconds: each used all 1024 generated tokens with done_reason=length, with reasoning prose in response; both unloads acknowledged. Downloaded artifact [17295029860](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50453573815/artifacts/17295029860) independently matches uploaded ZIP SHA256 156359cdf6ba0cb8bb88487d884c7cc081ce6c0993a801c75596ffa077101c0f.

The actual configured generic qwen3:4b tag has digest 359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7 and the installed template (SHA256 2d54db2b9bb29ce7db54fea63a891f5859603813c555b1f88b5e0994652897f9) appends an opening think block. The [Ollama registry](https://ollama.com/library/qwen3:4b-thinking) identifies that digest prefix as the 2507 thinking-only weights. The [upstream documentation](https://github.com/QwenLM/Qwen3/blob/main/docs/source/getting_started/quickstart.md) distinguishes the thinking-only and Instruct-only weights from the earlier hybrid model. This explains why three prompt-level attempts failed. Stop this prompt family.

## New bounded model screen

Use the explicit [Instruct-2507 Q4_K_M tag](https://ollama.com/library/qwen3:4b-instruct-2507-q4_K_M) (public digest prefix 0edcdef34593, listed size 2.5 GB; [model card](https://huggingface.co/Qwen/Qwen3-4B-Instruct-2507)). This is different model weights, not another prompt switch. Use the same plain Greek source, prompt, existing validator, source corpus, temperature, four threads, 8192 context, 1024 generated tokens, 240-second deadline and unload acknowledgment. Refuse mismatched tag, quantization, family, runtime, size or digest prefix, record the full actual digest and compare it again at completion. The registry exposed only a 12-character prefix; do not describe it as a full pre-pinned hash. Capture actual template and full replies. No raw rendering or think flag. The existing pinned Ollama runtime and bounded local transport remain unchanged. The production default is unchanged.

## Local verification

Recovered exact feature source ZIP inner hash c54fedf289fa792fa5b82a39cf8990160918c107dc8de00d91173735b1a572b8, applied exact staged one-line transport allowance, and reconstructed exact plain probe (SHA256 09a29f289ff25dea6d5bb8de16a731b684e0e372b12b9b58a92dd742f0a7f016). All six dependency pins match the prior captured report. Actual raw failures reframed into chat envelopes without changing their completion reason or output are rejected 2/2; both source/prompt contents exactly match the captured raw requests, and both cleanup requests are observed. This is negative replay, not fresh inference.

25 new tests passed; 82 combined focused controls passed; broader summary/Greek/transport selection 1001 passed, 1 skipped, 12 subtests passed. The two previous separate staged test modules were not reconstructed locally; the hosted preflight includes them. Exact locally tested Git blob IDs: probe 9a2bfb47d9f0fabac138919f9acbd4c21ff8e719, tests 6553f17b8efb8e2449fa2699fee88e7321823baf. Synthetic successful responses test projection only. Native output, complete semantic criteria, and resource qualification are pending. No redundant integrated workflow requested and no v1.0 claim.
