# Greek summary context and synthesis — 2026-12-01

Parent: 40753edb37a342027e07bbbbe83e9a58b31178c7. Draft PR #2. No release.

## Observed parent results

- [Platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46702394199), [PR tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46702410765), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46702394069), [candidate installation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46702394079): successful.
- [Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46702394090): Python 3.11/3.13, fresh Linux and actual audio upload succeeded; translation and summary jobs failed.
- Translation artifact 15518476645, SHA256 68901a0245b1d7058f94a68dbc83136d903291c2188f8693dd38ef3b8aa31403: 7 automatic passes, 4 reviews, 1 error. Protected retry translated both entries but corrupted LSAMT_B to LSAM:AMT_B; existing guard rejected it. Semantic errors remain.
- Summary artifact 15517797704, SHA256 3335c9bf3baf6e1ba347f07653e76d00b875a3793d9b3a7a2ad55485661600b7: 5/6 structural passes. Long Greek case took 826.824 s and timed out during final synthesis at 240.101 s. No summary persisted; original retained. 13 inference and 7 unload calls. This is not proof of OOM.
- Exact candidate artifact 15517432723 SHA256 c7803405dcfb70cd806090732391a91c9da7a7a72c9ce77b6edce9ce2a733b7e; inner source ZIP SHA256 193c956a6416ce8ce8181cad45f253cf3d5dc8c604f0286416897011e4262538 matched its manifest.

## Implemented

The actual sixth Greek map chunk selected a quoted false instruction at 450.5 s without the later sentences explicitly identifying it as a false example rather than a real decision. Quote-bearing groups now use the existing full-input compact map instead of the constrained sentence enum. The independent request verifier reconstructs this policy. Ten of eleven maps in that case retain the existing enum. Ordinary apostrophes do not disable the enum. A generated map can still omit context; this is not a guarantee of correct semantics.

Hierarchical Greek final synthesis now uses native Greek instructions, including preservation of essential conditions, names, quantities, negation, permissions, action status, corrections and source attribution. English and direct-summary behavior are unchanged. Existing source budgets, schema, token limits, timeout, retry and unload policy are retained. The change is not yet demonstrated to improve inference speed or semantic accuracy.

## Local verification

From the exact candidate archive, after editing: python -m pytest -q tests/test_*summary*.py tests/test_translation*.py tests/test_marian_translation.py tests/test_features.py — 665 passed (3.57 s). Includes nine new cases. Updated prompt contract assertions check equivalent native Greek requirements. Full collection found 1398 tests and one collection error (missing yt_dlp); no full-suite pass claimed.

Offline replay of the actual long Greek case reproduced all 20 original requests and the recorded final timeout. Candidate replay matched 18/20 request events exactly. The affected map preserved the full user input and options, with no isolated-sentence enum; the final request preserved schema and options and used the native synthesis instructions. The two changed responses were synthetic, not actual inference. Original chapter starts and total call count were preserved. No new model-quality or resource claim is made.

Locally tested source Git blob hashes:
- enhancements.py 0cb735def4455263f25e07135275712452a67aec
- tests/evaluate_summary_quality.py ce3f912cb1ff0ce72d2d4de9be9fb2a593100453
- tests/test_greek_summary_extractive_recovery.py 34ab4c457681f1383d01f4cf205ed833c4e65c92
- tests/test_summary_prompt_contract.py edab4f4a75f01cd2c0014689079eb6c2dfafa88a
- tests/test_summary_boundaries.py 1de385f48d12b8f5f7deb5381f662aaf467723ae

## Open work

Actual new inference, semantic validation, translation marker corruption, broader ASR/speaker and source compatibility, long-recording resource fit and packaged installation remain release blockers. All existing acceptance requirements remain in force. No redundant workflows manually dispatched.
