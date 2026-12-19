# Optional enhancement strict JSON read recovery — 2026-12-04

Parent e094c1ec0dfda4f2ae5d8ee473a07eb4bc750730, maintained branch, open draft PR #2. Source recovered from exact successful candidate artifact 15815851167 (run 47281242355), outer SHA-256 49e48f12df055c69e1f4cc63179f4c49899eee6c3766b64faab813cdcb00996a; manifest commit and inner SHA-256 c36f605063b111fa2336aa6e13261dd034b8bec6e1977cb5d00c279c05e691ab verified. Direct git ls-remote remains blocked by DNS. Parent library.py and original test file Git blob fingerprints match the exact repository content.

## Reproduction and correction

The prior optional-JSON recovery accepted Python JSON extensions and escaped invalid Unicode even when they made the original transcript detail endpoint return HTTP 500, and silently collapsed duplicate keys. Empty saved summary text was treated as absent rather than damaged. Injected SQLite fixtures reproduced both endpoint failures using a lone surrogate in translated text and NaN in summary metadata. These are test faults, not observed damage to the user's data.

The shared optional translation/summary decoder now rejects duplicate object keys, nonfinite constants and overflowing exponents, unpaired surrogates in keys and values (including nested lists), and empty saved summary strings. It retains legitimate escaped Unicode pairs, Greek text, existing valid content and actual SQL NULL summaries. The existing per-field read recovery withholds only the damaged enhancement, exposes an explicit warning, preserves the original and the other healthy enhancement, and never rewrites raw saved bytes. Strict backup still rejects invalid raw rows rather than silently dropping data. No new schema or semantic validation is claimed; parseable but incorrectly shaped enhancements remain outside this correction. The Unicode walk checks individual strings rather than serializing a second whole enhancement; additional validation CPU/memory is not measured on long recordings. An invalid field with several language outputs is withheld as a whole; raw bytes remain available to the existing SQLite preservation procedure.

## Verification

Focused exact parent with new tests: 15 failed, 14 passed (two actual FastAPI HTTP 500 responses among failures); candidate 29/29 passed in 2.32 s. Expanded selected library, batch, backup, highlights, export, metadata, restart and related regressions: 458 passed, 24 subtests, 1 deselected in 22.56 s on Python 3.13.5. Initial expanded run: 458 passed, 24 subtests, 1 failure, the native yt_dlp metadata-reuse test could not import unavailable yt_dlp; excluded only that test on the second run. No full-suite or fresh model pass claimed. Actual local API, SQLite, individual/batch ZIP, search and strict backup conflict tested; snapshots verified unchanged. No new hosted job manually dispatched.

Locally tested blobs:
- library.py: 9881abe3f2f25df2388d7e72061507d8baa0fd20
- tests/test_optional_enhancement_decode_damage.py: 1440c0ad9882b46c5d98e306f08fd4a4763aabdb

## Exact-parent hosted results

Platform tests 47281242175, browser QA 47281242183 and candidate archive 47281242355 passed. Independent QA 47281242170 failed overall: API/regressions on Python 3.11/3.13, fresh Linux installation and real file upload/Whisper/SQLite/exports passed. Actual translation job 144867616966 log reports 12/12 completed, 6 automatic passes, 4 review, 2 errors; no semantic approval. Actual summary job 144867617052 log reports all four short cases structural pass, long English and Greek structural failure (60.336 s and 912.57 s respectively). This is log inspection, not fresh full-output semantic grading or diagnosis of the long-summary failure mechanism. Previous provider failures remain unresolved; no new live-provider result asserted. Language quality, provider access, broader acoustic and resource gates remain open. No release criteria weakened or closed. Version stays 0.3.0.
