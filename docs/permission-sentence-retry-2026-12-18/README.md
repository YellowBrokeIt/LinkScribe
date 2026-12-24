# Permission-contrast retry framing — 18 December 2026

Parent 365cdc447131f9894eeb1f9c5bab628faee58d0b, feature branch and draft PR #2. The release gates and latest continuation were read before work.

## Exact-parent hosted evidence

The push workflows for unit/platform tests (50361426564), browser (50361426573) and candidate archive installation (50361426571) passed. Independent QA 50361426585 passed Python 3.11/3.13 API, fresh Linux install, actual file upload, both summary jobs and combined summary coverage; translation failed (8 automatic passes, 3 reviews, 1 error, all 12 cases completed). The recovered translation ZIP artifact 17256692557 has SHA256 0d4f68dd2febd0a1b2c445911104dcf3935ba77011a849d9555ae2243aded12b; the evaluation JSON SHA256 is 97a4694da4d7840fde39b42e659272f0b906b97ce19ae0cf16690ee69cf6f972.

Live-source workflow 50361426642 failed overall. Artifact 17255809785 (ZIP SHA256 0f87b2ef2665bde7578ccc9da77a9e3ee3591a703a1071375d7ea784ee3ee377) shows successful full Dailymotion acquisition, normal single-pass recognition, SQLite and exports/restart, and silence/white noise rejection. The independent tail checker failed one of 28 checks: "The world's changed Celia" occurs at 509.18–520.18 seconds, crossing the fixed 510-second lower bound. Three remaining anchors pass. No timestamp recovery was demonstrated by the normal individual run; no tail-window change is proposed. Other provider acquisitions still fail. The original source policy and strict anchor criteria remain.

## Translation defect and repair

The actual long English-to-Greek archive failed in its penultimate paragraph: the model joined requested and granted permission with a second complementizer instead of preserving the contrast. Its only retry returned English and introduced 1:14 PM. The existing permission guard correctly prevented saving the translation. A replay of all eight actual inference messages and schema fingerprints reproduces the original error on the exact production module. The retained fixture includes actual reply strings and SHA256 of canonical JSON with messages and schema (not full native execution metadata).

Reuse the existing bounded dense-paragraph sentence frame for a missing explicit permission contrast, with the same shared retry allowance, native Greek-script/complete-sentence response schema, explicit contrast instruction and per-sentence as well as complete-paragraph validation. The existing conservative splitter rejects ambiguous shapes, opaque identifiers, and numeric contrasts. Model, timeout, context, retry count, and acceptance criteria unchanged.

## Local verification

Recovered actual candidate-source ZIP (artifact 17254364154), inner ZIP SHA256 9f9963adfc150daf14fffdd3b4d535b5cd936ee6301c50e43aaad23fa4274d7f. Exact production parent enhancements.py Git blob 5d8a80acde5796581b5caa2b8e47dff0999b8511. New focused tests 0/6 on parent (unframed retry), 6/6 on candidate; all 1,421 selected translation tests passed in 15.90 seconds. The candidate matched the actual first seven inference message/schema fingerprints and responses, then issued the four-entry frame. Synthetic valid replies complete the pipeline, and actual echo, omitted contrast, changed number, copied sentence, and missing entry are rejected. The last paragraph's successful response is synthetic too. The earlier real replies contain material semantic defects (e.g. lost rather than granted consent, incorrect local archive and volunteers wording); preserving them in replay is deliberate and does not approve their meaning. No fresh native inference or full new-head app verification. Production and test blobs: 79fcb4678a4453dbc0cbef3d9113755898a0bbde, 97c07353fd21d7421638c93b32d7879100f731f2, 01d81f7ccfafff84ba4ebccd7f8e4af8cdbe3257.

Stage on the existing review branch using expected-head protection. No redundant expensive hosted matrix dispatch. Before integration or release, test real new-frame inference and address broader language quality rather than treating passing replay as semantic approval. Provider, tail, speaker and whole-machine resource gates remain open. No version change.
