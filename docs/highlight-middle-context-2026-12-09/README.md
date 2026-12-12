# Non-closing source-highlight context — 9 December 2026

Parent: `e2c2ad5b6538f1a285ca24669da6f4d8a7cfcf0c`, verified as the current branch and open draft PR #2 head. Stable branch unchanged. Version 0.3.0.

## Defect and fix

The parent only considered complete compact groups when **no** ordinary candidate fit the selection budget. A small routine passage elsewhere therefore excluded a high-priority middle decision with a mandatory qualification when the decision's optional neighbors were too large. The final-decision reservation did not cover this case. Six constructed English/Greek regression cases reproduced omission of both original decision and qualification, while routine passages were selected.

The existing compact candidates with priority >= 4 and bytes within the existing budget now participate in ordinary ranking when some ordinary contexts fit. This does not force any individual selection, change dependency grouping or ranking scores, expand byte/segment/excerpt caps, add generated text, or modify any source, schema, model, provider or release criteria. The previous all-contexts-too-large fallback and closing reservation remain in place. Low-priority filler and groups that cannot fit remain on the previous path. This is a conservative heuristic, not general discourse or semantic understanding.

## Actual local verification

Python 3.13.5, complete production `source_highlights.py` imported in each run, no model substitutions. Exact parent blob `9ec90ae5d17d5628c92cfbc5035188f37daf59be`, candidate `b103d9de0e5e39c340ec58099112d7e564dd0c1f`. New test blob `d76026dcf592a93e2dcff87a16c41a618af30850`; unchanged previous closing test blob `781a4b6946cab36667435b767f6bb2240cde1ffa` verified.

Commands from local working directory with parent/candidate module directories and the two exact test files:

- `PYTHONPATH=$PWD/parent pytest -q --tb=no tests`: **14 passed, 6 failed**, all six non-closing bilingual decision inclusion assertions.
- `PYTHONPATH=$PWD/candidate pytest -q tests`: **20 passed** in 0.20 seconds. Exact original text/time binding, unchanged input, determinism, budget, mandatory-group retention and negative controls for filler/oversize/dependent groups. Previous 11 closing-context regressions remain passing.
- Independently ran the existing 240-segment fallback-case construction and digest calculation (from test_highlights_context_memory.py). Both variants matched the frozen expected digest `a9625a5b996b3721ad10d42aff02e6b1e629661f1b85755ec24f96b9c9068da0`.
- Separate fresh processes selected and validated the existing 6,000-segment synthetic generator's output (648,000 source UTF-8 bytes). Parent 0.476 s, 110,612 KiB process peak RSS; candidate 0.453 s, 110,636 KiB. Both output digests `efd4cbd4737827d4bedd7b03ce4115603752fab44079e46803114fb6d4382966`. These are single-run local measurements, not statistically significant performance improvements or whole-app resource tests. Full frozen corpora tests were not run locally; a separate approximate JS context-size inspection of the retrieved existing fixtures found no over-budget contexts in their unmodified cases, not a substitute for the Python frozen output tests.

## Hosted and local blockers

Exact parent push workflows [independent QA 48301460648](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48301460648), [platform 48301460755](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48301460755), [archive 48301460696](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48301460696), [browser 48301460674](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48301460674), and [PR platform 48301474336](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48301474336) all completed with failure. Push platform jobs Linux 148294551052, macOS 148294551521, Windows 148294551590 had empty steps. Linux log retrieval returned HTTP 404 BlobNotFound. No demonstrated code-level cause from those logs and no redundant manual retry. Direct Git access failed DNS resolution. Local PyAV, faster_whisper, yt_dlp and ctranslate2 absent; a fresh bounded pip installation attempt returned no matching distribution for av. No available local Whisper/GGUF/model.bin files found in the searched paths. Actual audio/model/full browser and frozen corpus runs remain unverified at this head.

Next work: recover an execution environment for actual speech/language and platform verification; no acceptance gate is closed by this narrow source-highlight correction.
