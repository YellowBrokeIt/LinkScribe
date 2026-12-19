# Reject language-labelled source echoes — 19 December 2026

Read the release gates and continuation #7854960496. Draft PR #2 head 365cdc447131f9894eeb1f9c5bab628faee58d0b; staged parent 1cd6428475e0ff7fc298e6e2d9d205ff97512060, five ahead/zero behind. Stable branch unchanged.

## Actual direct EuroLLM result

[Run 50400587030](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50400587030), job 155501724757, completed 18 December 22:25 UTC with exit 1. Controlled tests 90 passed; exact pinned runtime/model download and import passed. Downloaded [artifact 17272123414](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50400587030/artifacts/17272123414) with eight files. ZIP SHA256 64348351d07db50428e8a6546e9d3e0b89ee146b760aaaaa4fdeb805c8cf02a0; translation.json a6ce5a7e01b14fcf906e6e207d8834eb3b5945f739b5a0e6316092f86df7ebc9; memory.json 39d9e63c5cddee46934f3fb25b40bd537888a854df6faec0d777df5f43cb9ebc; server.log 6b9b8c1d5888a75ba600d1059b011a122503dfc4e13034a7215ff781be30eabe.

Actual 1 automatic pass, 1 review, 3 errors (same totals as structured candidate). 171.043s evaluator, 171.982s probe. Peak combined RSS 2301.4 MiB/PSS 2287.5 MiB from 575 samples, under 6144 MiB process budget, not whole-machine fit. Model and sources unchanged; actual host ~15.6 GiB. Model digest 547e36b6647456d89bf4d50d2846a93746efad3cda4eca797d7e14f69d3799ed. The direct protocol follows the public model card https://huggingface.co/utter-project/EuroLLM-1.7B-Instruct but actual output is not adequate.

- Greek roles: both responses are exact Greek source text with a newly prepended “Greek: ” label. The experimental fragment checker rejected the target label only, and the common validator missed the modified exact copies. Recorded review, not a valid translation.
- English Bitcoin amounts: output rendered sats as “σάκς”/“σατ”; explicit financial value/unit validation rejected the result.
- English objects/time: the only automatic pass still changed completed past return/retention to present-tense wording. No semantic approval.
- Long English archive: numeric validation rejected the output; first passage changed counted interviews to recorded interviews.
- Long Greek meeting: source echoes with Greek labels in all three inference responses; numeric validation ultimately rejected. No faithful output.

Reject the direct EuroLLM candidate as well as the earlier structured candidate. Retain the actual artifacts; do not repeat it or promote. No new model run or frozen fresh validation cases used.

## Production repair and local verification

The shared translation path now recognizes exact or near-copied source-language prose disguised by an added English/Greek label. It compares the body only for detection, reuses the established conservative prose checks, preserves labels on legitimate translated text and never rewrites output. Check before appending each dedicated/plain or JSON fragment, and again at final result admission (including dedicated external backend). No new inference or changed model/decoder/acceptance rules. This is a narrow false-success prevention repair, not a semantic-quality improvement.

Recovered exact draft source archive artifact 17254364154, verified inner ZIP SHA256 9f9963adfc150daf14fffdd3b4d535b5cd936ee6301c50e43aaad23fa4274d7f. Reconstructed both staged production files from the exact published diff; parent Git blobs enhancements.py 79fcb4678a4453dbc0cbef3d9113755898a0bbde and marian_translation.py f8aef3541cc3bf0ff920aee19b952b69f5b6b599 match the repository and native report SHA256. Candidate enhancements.py 62d380798bf2db4cbf14065b36a305f91b228402 and test af5088267a5bc8e584cace275931c2f4ec8f4644. Both actual captured message bodies verified against artifact, positive controls synthetic.

Local focused suite parent 4/12 (8 failures, including actual worker accepted source-labelled Greek after two calls), candidate 12/12. Actual FastAPI worker with replayed native output: one inference instead of two, durable warning, original retained, no saved translation, explicit 404 for four translation exports, original export verification, validated backup restore, independent SQLite process read. Missing translation still fails complete workflow. Combined local command PYTHONPATH=. python -m pytest -q tests/test_translation*.py tests/test_marian_translation.py --disable-warnings: 1462 passed in 13.59s. This includes base archive tests and the new test, not the four other added staged test files. No fresh native inference; direct Git DNS unavailable; GitHub object publication used exact tested blob IDs. Full hosted exact-head verification is still necessary when the accumulated staged production changes are consolidated. No gate closure, version change, model promotion, provider changes or weakened checks.
