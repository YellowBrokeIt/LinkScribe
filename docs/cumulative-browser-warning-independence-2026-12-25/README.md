# Cumulative application / browser DOM integration and independent subtitle warnings

25 December 2026. Parent 50b4fd8032649231d405a0052b7485fa8556baaf, draft c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES and continuation #8063581086 before work. No changes to version, supported inputs, model settings or release gates.

## Recovery and integration

Recovered source artifact 17728649153; inner ZIP SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc (archive base 4fd493d84dce8eeb241f908f851e5e0c1633604e). GitHub compare reports 34 commits ahead, 0 behind. Reconstructed all eight changed production files and all six modified pre-existing test/evaluator files from the exact compare patches; verified Git blob hashes before execution. Other unchanged files from source archive; new test files and documentation from previous cumulative commits not all materialized. This is not a full exact test-tree run.

Verified parent production blobs:
- app.py 56bd58d0b8af99c38bae24c527ac0002668a61a6
- desktop_launcher.py bcb67acf8ee4f841edd188926c6f03984f22d7aa
- distribution/linux_bundle.py 5ce5525d89c7546c249e2b1b0cc2e94b1f3ce42b
- runtime_check.py 6989942d3bc85c0e48d221aa8fde2233ca0a6cfd
- sources.py 5d0ddc94e8e9ac084b844bdedc123a3af2e47708
- library.py 755705fc0311ac33bf13e3ab76884484dee593ce
- library_backup.py ea8d58217f00c6980e06e68b5c4b1fbc251a23a4
- enhancements.py e67718c8575ca67ed6bd376f1b4ee98e5d235037

From repository root, PYTHONPATH=.:tests python -m pytest -q --tb=short with these selections:

1. tests/test_backup*.py tests/test_library*.py tests/test_restored_library_edits.py tests/test_greek_closing_source.py tests/test_greek_lost_volunteer_context.py tests/test_translation_equipment.py tests/test_translation_monetary_donation.py — 758 passed, 2 skipped, 20.82 s.
2. tests/test_app.py tests/test_batch*.py tests/test_export_selection.py tests/test_process_recovery.py tests/test_processing_warnings.py tests/test_highlights_integration.py tests/test_dense_recovery_current_integration.py — 716 passed, 9 skipped, 31.09 s.
3. With LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium, tests/test_saved_summary_browser.py — 1 passed, 11.39 s; tests/test_audio_review_browser.py — 1 passed, 13.58 s; tests/test_recognition_status_browser.py tests/test_submission_reconnect_browser.py — 7 passed, 13.94 s. Real Chromium DOM, source chapter/advisory navigation, editing, stored summaries, reconnect and status behavior; existing test harness uses in-process ASGI/controlled bindings, not browser loopback HTTP or real native recognition. This resolves the prior browser DOM test limitation only, not the entire browser usability gate.

## Newly reproduced bug and correction

A damaged history field prevented the batch warning reader from reporting independently verifiable current subtitle unavailability, even though the library view and archive correctly recognized the NUL character. New regression creates two actual batch records via API with controlled acquisition/translation and real SQLite, damages one record's metadata (invalid JSON, invalid warning list, prohibited metadata), clears in-memory jobs and exercises durable batch and library API, ZIP and raw record preservation. All six parent cases failed because the batch warnings omitted the NUL note. The fix independently admits current source and translation availability even when historical metadata is damaged; retains the damage notice, no false change to the original text or metadata, and healthy peer unaffected.

Candidate verified library.py blob 872f86493b2f97f2fca1593bb8a361e190b0a569, test blob 8108d7730c32295a2bc7d8e64e073e99039675e0. Run:
PYTHONPATH=.:tests python -m pytest -q --tb=short tests/test_batch_warning_source_independence.py tests/test_batch_warning_damage.py tests/test_batch_warning_storage.py tests/test_metadata_warning_salvage.py tests/test_processing_warnings.py tests/test_subtitle_literal_text.py

62 passed in 6.29 s (9.68 s elapsed, 162348 KiB test-process max RSS). Parent new case run 6 failed in 1.51 s; observed batch warning was only the metadata damage notice or the notice plus retained history. Candidate verifies both actual warning types and original damaged metadata unchanged. Counts above are separate selections, may overlap, and must not be added as a unique full suite count.

## Remaining blockers

Full suite collection stopped with ModuleNotFoundError: yt_dlp; faster-whisper, av, ctranslate2 and onnxruntime absent; pip download faster-whisper yielded no matching distribution. Direct Git DNS lookup fails. GitHub Actions exact draft job 159155250522 still HTTP404 BlobNotFound at 11:23 UTC today. Native ASR, full dependency install, provider, semantic quality and whole-machine memory gates open. No blind expensive hosted rerun, no bypass of browser or provider restrictions. Current browser checks are explicit owned fixtures, not a substitute for complete real browser transport/media checks. Candidate remains isolated for further full-tree and native qualification.

Local raw log SHA256 fingerprints (not substitutes for raw logs):
- parent backup/library/language selection fd8bb84a1ad33ba9192bc666bfb636cd3da573e42c2b88e682dce9134187a963
- parent API/batch selection 00ced1fa37417a76ff382922ab35d339e859b3c94c7eaaa4143da289cab8c645
- parent Chromium summary 4cb8b45864899058995261f71799427b7354ddc2058e8ec86bfac4479db3a456
- parent Chromium audio review 14be8fa06ec4d494614cadd8ce9ea153e0d2e8167a208bace6f7a3bf921fd76c
- parent Chromium status/reconnect 5b2aa64bf58a09a952763f84cc6f001db20c6091d2e5e3b3bbde06ca8397d226
- parent newly failing regression bd1f9c90169ce2a9ccdbd2447720c4e90125d9592f5796330d67e33f27cf7a1f
- candidate selection ba36c72482a1b555af01f082469de268594faebe91608487fa6125f326044e6c
