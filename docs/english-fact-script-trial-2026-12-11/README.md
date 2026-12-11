# English fact script-budget trial — 11 December 2026

Production feature HEAD remains f8b61f9256c5fa3b2db904771ca72946c1214f2e. The isolated full word-budget trial at 62418e123db01f9e407b54d28a4bd6dee3f9bc11 failed; do not promote it.

## Actual failure

- [Run 48793221930](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48793221930), job 150011479250, finished with exit 1. The native case completed in 142.319 seconds.
- Downloaded artifact 16526048008, SHA-256 5ede7b543876ad97a2a4eb79b4e460d4c6e057baf2d1c4da901b21bcc32cd756, matching the logged upload digest.
- Five actual inference calls: two regular maps, then three constrained maps. The second regular map saturated its length cap, triggering the existing recovery route. The third constrained map included new Han runs ("会计" and "尚未confirmed"). All nine constrained facts met the earlier word grammar. The existing independent production script guard rejected the response before synthesis.
- Original transcript, TXT/SRT/VTT/JSON/ZIP exports, database reload and fresh-interpreter retrieval remained intact. Summary and chapter checks failed; source request coverage was incomplete because inference stopped. No accepted semantic result. The first two constrained maps omitted information and one contained "personalstory".
- Runtime and corpus identities, all before/after source hashes and all actual responses are retained in the artifact.

## Candidate

On a fresh review branch, reuse the exact prior application trial and tighten only its experimental fact-token grammar to Latin ranges, numbers, common English punctuation and currency symbols. The owned English fixture contains ASCII plus curly apostrophes and euro signs. Keep the existing 16-word, 138-character, three-item, token and byte budgets, prompts, model digest, original production script guard, and all independent evaluation checks. Both the trial's application validator and observer reject the exact captured foreign-script facts. No production files or gates are changed; this narrower grammar is not suitable for general mixed-script sources. No semantic approval is implied.

## Local verification

Recovered exact feature source from candidate archive artifact 16516012779: outer SHA-256 125abc6aa80fb0047d254e36a7247775f8092b738d3ffcabf2146d5a5f6e902b, nested source SHA-256 621558dea792a7edd56ff005a79ca86b65fc7fc561c2d05f5c980de92fcfcdcb, exact manifest feature HEAD. Reconstructed the prior full probe verbatim; SHA-256 b4a426210479450528d13fbc7774f7d9295c81519021e3b7d2689178cf9d62d1 matches its actual run. Production enhancements and evaluator hashes also match the actual run.

17 focused controls (actual captured maps, script and existing size bounds, currencies/Latin names/punctuation, preserved schema), 33 combined fact controls, 462 selected summary tests passed on local Python 3.13.5. The first two captured constrained responses still pass structural checks; the third is rejected by both validators. New executable SHA-256 17f5d2065c1bcd2540b3e57ce603737f5e2c478087bb0be90dfe5831b56c8a4c, Git blob 8470a5e37585274e453b97bf2dad55d50639b5d0.

Local native execution unavailable (no Ollama binary, 4 GiB cgroup memory, DNS unavailable). One path-restricted native full-case trial is provided, using unchanged runtime/model pins and evaluator. Native schema enforcement and source-grounded meaning remain unverified. If still inaccurate, reject this experimental approach; do not weaken thresholds. General bilingual semantic quality, natural ASR/speakers, provider coverage and full-machine resource fit remain open.
