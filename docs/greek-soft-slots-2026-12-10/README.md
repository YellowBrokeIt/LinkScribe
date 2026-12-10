# Greek source-slot soft-budget comparison — 10 December 2026

Development only; parent 6f20e3b500d95aacf87b90320dac8d9a0b242773. Version 0.3.0. No production change or gate closure.

## Actual failure

[Source-slot workflow](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48555340952), job 149182931752, artifact 16409682954; ZIP SHA256 a905e30defeacd2f97a532e7f223571f9745099085c91c9bee74090511dfa09c; source-slots.json SHA256 ef31a66d361838056c9d9309d5e3ea4180d1d81fe8e05db635bd2fb247b917fb. Both cases failed (153.993 and 145.345 seconds). Six of eight source fields reached the exact grammar cap and ended with fragments such as "αλλά μόνο.", "επειδή.", "η παράδοση θ.", "έγραφε α." and "παρουσιαστεί ω.". The quotation case also incorrectly made one of the two confirmed meetings pending. Mandatory coverage and punctuation did not ensure meaning or complete sentences. Both actual replies were replayed through the original validator and correctly rejected.

[Independent production QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48555340665), artifact 16412983824, reports 4/6 structural summary passes. Workshop's structural pass still omitted the owner notification/recheck condition, per-bicycle contrast and safety caveat; it changed conditional postponement to past-tense postponement. Quotation exceeded the existing direct length limit. Long Greek failed after 1220.293 seconds, 20 inference requests, with bounded-reduction warning. No semantic approval. Fresh Linux installation, API Python 3.11/3.13, real upload and translation execution passed; platform, browser and archive workflows also passed at this exact parent.

## Comparison

Keep the four original source IDs, mandatory slots, source text, model/runtime, one request, 1024 generated tokens, 240-second request limit, four threads and post-response validator identical. Remove only native character and punctuation grammar bounds from the four text fields; state their strict existing admission ceilings in the prompt and use concise clause/word-count targets. This avoids forcing a period at the cap; the unchanged validator still rejects incomplete, cap-saturated, overlong, count-changing or missing fields. The JSON object/key contract and chapter title bounds remain. This is a joint prompt/decoding experiment, not a controlled attribution of any improvement to either change. No silent truncation, no increased budget. Existing production behavior and prior experiments unchanged.

## Local verification

Recovered exact parent source ZIP from artifact 16410361813, manifest inner ZIP SHA256 d98424785e1f1f48eddce9595961fc20d552a2e11343cf5c713194c2592de9c9. Production enhancements.py SHA256 d7b6921ec7d874f6c98554843ed5b196148e405da51e9d4317748b0f9361a193, matching the actual source-slot report. 12 new transport/admission controls plus 18 previous controls passed (30/30); selected summary and Greek tests passed 548. Both actual invalid replies still rejected. Mock valid outputs are not model evidence. Workflow YAML parsed locally; native inference remains unverified. A new path-scoped trial is included; normal feature-branch workflows may also run.

The soft bounds may yield oversized replies, incomplete sentences below the cap or material omissions; the unchanged validator cannot prove semantic fidelity. No promotion without fresh native results and independent meaning review. Long Greek, translation, broader ASR/speakers, provider access and whole-machine resource gates remain open.
