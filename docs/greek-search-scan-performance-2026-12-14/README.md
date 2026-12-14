# Greek library search scan performance — 14 December 2026

Exact parent: d2f72b8443439e644a5ab0156797a21e13f70e60; draft PR #2. No release criteria weakened or closed.

## Actual parent results and remaining quality blockers

[Platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49205350804), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49205350762), [candidate archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49205350761) passed. [Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49205350766) passed both Python API jobs, fresh Linux installation, actual upload, and native translation execution. Five of six native summaries passed structural checks; long Greek failed after 1057.640 seconds, with a final 240-second synthesis timeout, original transcript preserved. All 12 translation cases executed (9 automatic passes, 3 review, no errors), not semantic approval. Actual output still includes "Βιτκοιν" for Bitcoin, "Nicholas" for Nikos, and substantial long Greek grammatical and meaning errors. The English consent summary omits Hana's obligation to return the recorder; the Greek workshop summary contains corrupted wording. No claim that the search change resolves these problems.

Exact recovered source candidate artifact 16714201720; manifest-bound inner ZIP SHA256 f1a5959c3427bb06f076a30707edc50776b4fb08a7ab77b51d2b9d282c334a6c. Direct git DNS unavailable. Parent library.py blob 6d1dd1fb663fe944199c62af0be18d9435615d43 independently matches GitHub. Actual report artifacts: 16715305209 (summary, extracted SHA256 5766c566d6ca3b52a5a535c84e18f1f52cd8afbcd950acc79b872038107cbfd4), 16715153403 (long Greek, 84ac71daa2ca3331de56dd4ee265521992b2de7cbca1169f74dc9d9727a98e66), 16715052770 (translation, b6ebeb03cac0bf7936fad87a7fa09f590ed8223b42f5f215d438f2a6ab23e1f8).

## Implementation and local verification

Previous accentless search incurs a full Unicode mapping scan even when no Greek accented characters occur. Use nine disjoint native string replacements and an ASCII fast path, after the unchanged canonical caseless normalization. No schema/index/migration, search semantics, source data, provider or AI settings changed.

11 new equivalence tests, 92 combined focused tests, 555 selected maintained local library/backup tests (12.02 s). All Unicode scalar values separated by spaces, 500 seeded mixed strings in four normalization forms, exact accents, diaeresis, literal characters, damaged caches, paging and backup/restore. These verify equivalence rather than new accuracy thresholds.

Actual SQLite scan, 1,000 records, 8,517,500 characters (500 copies of owned long Greek photo-archive QA text plus 500 synthetic English recordings), no-match query ΑΝΥΠΑΡΚΤΟΩ, seven paired alternating runs with the previous fold and candidate fold on the same connection setup/database. Parent seconds: 0.744913, 0.694473, 0.670036, 0.729705, 0.647619, 0.867710, 0.792380. Candidate: 0.361846, 0.360212, 0.391803, 0.452731, 0.342808, 0.361531, 0.380855. Median 729.7 ms to 361.8 ms (50.4% lower elapsed time). Five additional actual queries and applicable next pages returned identical records. This is a local synthetic-library measurement, not a whole-machine or long-media resource qualification.

Tested blobs: library.py ddda904a3bc269eca956df8b4d8037e2ccf0901f; tests/test_library_greek_search_fold.py ce77141814272a21ff13a7707ef2b3fbf38a2a5a. No full local app or fresh model run; no manual redundant hosted retry. Version remains 0.3.0.
