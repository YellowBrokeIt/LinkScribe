# Exact recovered baseline — 2026-12-30

Source commit 149986a900eb08ef6ac1b7480ac434b1ad2a2a45. All 3,768 source files in the user's archive compared against the complete recursive Git tree, zero hash/size/mode/path differences. Archive SHA-256 0d26b2b12bf9f63b8dfcd1b31896458c3d1a7721dad730813aaa78feae9982a0. This resolves the prior source-recovery blocker.

Environment: Linux, Python 3.12.16; declared requirements and CI test dependencies installed successfully. Native imports and CPU compute types passed; native audio decode plus VAD on a real retained Greek FLEURS recording passed; application / and /health returned HTTP 200. Actual ASR model inference, generated language semantic review, remote providers, cross-platform and full browser qualification remain outstanding.

## Maintained suite, unmodified baseline

Command: python -m pytest -q. 8,282 collected. No tests removed or weakened. All 24 failures retained below. This is the unmodified baseline, not a full rerun of the separate ZIP64 correction.

```
FAILED tests/test_batch_backup_write_integrity.py::test_batch_short_write[False-2]
FAILED tests/test_batch_backup_write_integrity.py::test_batch_short_write[False-5]
FAILED tests/test_batch_backup_write_integrity.py::test_batch_short_write[False-10]
FAILED tests/test_batch_backup_write_integrity.py::test_batch_short_write[True-2]
FAILED tests/test_batch_backup_write_integrity.py::test_batch_short_write[True-5]
FAILED tests/test_batch_backup_write_integrity.py::test_batch_short_write[True-10]
FAILED tests/test_batch_backup_write_integrity.py::test_batch_normal_archive
FAILED tests/test_batch_derived_subtitle_warning.py::test_only_candidate_segments_are_decoded
FAILED tests/test_batch_incomplete_terminal.py::test_incomplete_terminal_visible[True-queued]
FAILED tests/test_batch_incomplete_terminal.py::test_incomplete_terminal_visible[True-working]
FAILED tests/test_bundle_inventory_preflight.py::test_zip64_trailer_is_admitted
FAILED tests/test_caption_admission.py::test_regional_preference_and_unicode
FAILED tests/test_caption_admission.py::test_empty_after_unescape_uses_next_same_language
FAILED tests/test_caption_admission.py::test_no_cross_language_fallback - Fai...
FAILED tests/test_diagnostics_import_safety.py::test_audio_package_discovered_without_importing_parent_or_child[namespace]
FAILED tests/test_diagnostics_import_safety.py::test_top_level_namespace_parent_is_discovered_without_import
FAILED tests/test_features.py::test_runtime_prefers_supported_deno_and_falls_back_to_supported_node
FAILED tests/test_features.py::test_node_october_2026_patched_release_floors
FAILED tests/test_library_segment_phrase_search.py::test_original_literal_matches_and_no_unrelated_matches[UTF-8]
FAILED tests/test_library_segment_phrase_search.py::test_original_literal_matches_and_no_unrelated_matches[UTF-16le]
FAILED tests/test_library_segment_phrase_search.py::test_original_literal_matches_and_no_unrelated_matches[UTF-16be]
FAILED tests/test_standalone_receipt_encoding.py::test_malformed_text_bytes_never_authorize_cleanup[UTF-16le]
FAILED tests/test_standalone_receipt_encoding.py::test_malformed_text_bytes_never_authorize_cleanup[UTF-16be]
FAILED tests/test_translation_financial_marker_grammar.py::test_exact_marker_corruption_is_excluded_before_generation
24 failed, 8178 passed, 80 skipped, 1 warning, 68 subtests passed in 360.16s (0:06:00)
```

Early diagnosis: the batch archive fixtures omit position; caption expectations conflict with the already-documented literal entity fidelity correction; two runtime mocks return strings despite the production version parser now reading bytes. Other failures require review before deciding whether the application behavior or fixtures are wrong. The separate ZIP64 fix is demonstrated by 96 focused passing tests, not by waiving its baseline failure. Version remains 0.3.0. No release criteria weakened or gates claimed closed; no stable branch or existing PR changes.
