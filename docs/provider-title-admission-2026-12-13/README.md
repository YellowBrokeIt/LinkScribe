# Optional provider title admission — 13 December 2026

## Baseline and scope

Development e54dc35fe7a4626558e30891fb515e7051b3df2d, draft PR #2; stable 71812b370eeb49774a465331290442a817eeb49a. Recovered actual candidate archive artifact 16658565160; outer SHA-256 32bb4bf77e94c2ba378de298578d59a91bf3ab27f0f52abbe4905b05d667a8ac, inner archive c31d594b33a412a82069ba07ebea9ec59379b842022e94da184e2f96676c5f9a; manifest binds exact head. Local parent app.py Git blob af1d2eeee4e095718e20df12e6750818080ca0b0 independently matches GitHub.

## Actual grouped Greek trial review

[Exact native-tail run 49086601546](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49086601546), artifact 16665161108; downloaded ZIP SHA-256 3c5082ff35ecbc30842fd2bab98e522e8fc17d382e3452c1746bdc96ce4f2f5b matches GitHub and upload log. Exact trial 03c1cb7151bef62bc063a32ca403f9ef782541c7, Ollama 0.40.12, Qwen3:4b digest 359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7. Fresh synthesis completed in 98.074s, 555 tokens, unload acknowledged in 0.002s. Eight structural checks true; 30 prior events were replayed, not fresh. Artifact semantic_quality is unreviewed. Independent comparison to the exposed source and existing important-facts list rejects semantic promotion:

- 96 files retained, 72 distinct images retained, but 24 duplicates omitted.
- 54 permitted and 6 refused are present; the 12 unanswered cases become the malformed phrase "12 ανεπισταμένη απάντηση"; 18 excluded and pending-versus-refused nuance not explicitly retained in generated text.
- Replacement date/time retained, but "για την ανάγνωση" confuses the reading room with a reading event.
- Approved cap and unaccepted estimate present, but "Ορισμένες εκτυπώσεις έχουν εγκριθεί" implies approval of specific prints; no payment/unknown expenditure omitted.
- Original quote's criticism omitted, conditional foreign-language caption verification lost, grammar defective ("Η ομάδα παραλάβει").
- Separate verbatim source appendices retain final permission limitation, roles and volunteer counts. They are source excerpts, not generated summary successes. The private contact details and source-wide restriction are not fully represented.

No promotion, no new cosmetic synthesis trial. The native result is a structural success only, not a release gate closure.

## Independent defect reproduced

Exact parent coerced optional extractor title metadata with str(...), including structured values, blank whitespace after truncation and unpaired surrogates. With a constructed malformed Unicode title and otherwise successful simulated transport/recognition, the real batch worker's UTF-8 export failed, then the real journal acknowledgement rejected the bad title, aborting the whole batch before the next item. Parent focused run: 4 passed, 8 failed. This is a local reproduction, not evidence that a real provider delivered this value.

Correction: retain valid bounded string titles as before, otherwise use the existing provider-name fallback. No change to source URL, extractor object, media admission, provider access, ASR or output format. Structured metadata is not stringified or displayed. Existing 180-character bound remains.

Local selected regression command:
```
PYTHONPATH=. pytest -q tests/test_provider_title_admission.py tests/test_provider_metadata_reuse.py tests/test_link_metadata_admission.py tests/test_batch_live_deletion.py tests/test_batch_ack_text.py tests/test_batch_saved_record_recovery.py tests/test_backup_validation.py tests/test_library_unicode_search.py --tb=short -k 'not native_yt_dlp'
```
Result: 163 passed, 2 skipped, 1 deselected in 3.59s. All 12 new tests passed. Two integration tests exercise real ASGI API, batch worker, journal/SQLite, exports, backup restoration to another SQLite file and durable reread with in-memory job dictionaries cleared; only provider extraction/transfer and recognition are simulated. Archive member contents equal after cache clear, not a new server process. Native yt_dlp test excluded because dependency unavailable; no live provider or real speech test performed. New app blob 02de79edc70967419f96e8406c05c40515c154cb and new test blob fd78922cf194c2ac619458a35454cec1ea145687 bind tested files. No whole-app suite, full resource or semantic approval. No acceptance gate weakened; version remains 0.3.0.
