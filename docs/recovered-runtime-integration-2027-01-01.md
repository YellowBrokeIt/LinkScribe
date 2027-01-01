# Recovered runtime integration and stale runtime fixtures — 2027-01-01

## Exact source and scope

Read the release gates and the previous library-preview evidence. Draft PR #2 remains c7d4f84478a0a70a7ed22924048cf0a30544b9f7. The latest cumulative review parent is fd0908a97865a80fcb979f343539132c76410ebd, 201 commits ahead and zero behind PR #2. The archive base 149986a900eb08ef6ac1b7480ac434b1ad2a2a45 is 40 commits behind it.

Recovered the user's source ZIP (SHA-256 0d26b2b12bf9f63b8dfcd1b31896458c3d1a7721dad730813aaa78feae9982a0). GitHub comparison returned 107 changed paths, of which exactly 14 were outside docs/ and tests/. Reconstructed all 14, verifying each old and new Git blob hash before writing. Thus all changed production/packaging/UI source paths are synchronized; the test corpus is not fully synchronized (55 changed/added test paths). Exact reconstructed blob identities:

- app.py: 9ded253e000866441ed8049d82d94fc69a2207e4
- asr_coverage_review.py: 0f7e9c66d14bd65e163add60947051bc1c73749a
- batch_store.py: 2e7fb1f3cbd2fd0727b2aaf26df6b533ef188240
- desktop_launcher.py: 9fa2a3c26a7db9fde8e1321d9cbc37576aa121d8
- distribution/linux_bundle.py: 8160799dc8c2ef82250502366c16b87b7fce8b1a
- enhancements.py: c819d8099fbc9d8d2cdfa08fd36c5c578ade808e
- library.py: 4c9705b37b0d110d08880c79c1da43b1a5f25700
- library_backup.py: 4517b2baa82ddae7471ef3620678e58ad0ed4d53
- marian_translation.py: 04dce1dae89d297bb194d5d2e6bdbd3f80a0b9a7
- runtime_check.py: 541f905b94e6a00401a47ed8da7f1df51815cb4e
- source_highlights.py: a5a9f621600b9730891365d9105b095896e8e58d
- sources.py: ef2331d65c6605f4e151da9bc6bd6a2bd9bd6714
- static/index.html: c310b5a4375ef9558af631c47b7c13a8c39906ae
- translation_weekdays.py: 41481fd02ff2c237d7dda6a3c734abd463e5244a

Compilation and actual app import succeeded (0.3.0). No production source, release criteria, defaults, provider policy or resource limits changed by this checkpoint.

## Observed regression and correction

Initial HTTP/features/library selection: 183 passed, 2 failed, 3 skipped. Both failures were runtime-selection assertions. Exact parent tests/test_features.py (08e1ffaeff7a255371bfe0bb731603c4aa334a3b) still replaces subprocess.run, while production now calls the bounded Popen-based reader. The original fixture consequently consults the real environment rather than its fake version map. Update the two test doubles to replace _bounded_version_stdout, preserving every assertion, input version, parser and selection behavior. Independent actual-child runtime fixtures remain in the test selection. Exact candidate test blob b214e0e225daecb13fe0c50d2e9c0f42c073d52f.

```sh
python -m pytest -q tests/test_app.py tests/test_features.py tests/test_library_paging.py tests/test_library_title_phrases.py tests/test_library_source_link_search.py tests/test_library_search_cache_damage.py tests/test_library_translation_search.py tests/test_runtime_version_admission.py tests/test_runtime_version_bytes.py tests/test_runtime_executable_binding.py tests/test_runtime_symlink_binding.py --tb=short
```

229 passed, 3 skipped; 18.66 s pytest, 22.54 s wall, 199200 KiB peak RSS. The other selected files are unchanged in the archive comparison.

## Practical integrated evidence

`python -m pytest -q tests/test_process_restart_workflow.py::test_real_http_upload_link_batch_restart_and_restore --tb=short`: passed in 6.48 s; wall 10.91 s, peak RSS 166172 KiB. Actual loopback HTTP, multipart owned WAV, link and mixed batch, worker, SQLite, speaker/translation/summary persistence, source highlights, Greek search, title edit, ZIP exports, process exit/restart and fresh backup restore with matching records/exports. Provider, decoder and model outputs are explicitly controlled fixtures, not fresh inference.

`LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium python -m pytest -q tests/test_audio_review_browser.py --tb=short`: passed in 17.76 s; wall 22.18 s, peak RSS 256272 KiB. Real Chromium DOM, ASGI/SQLite bridge, source-review navigation, edits, mixed batch, persistence across ASGI lifespans, mobile widths. Browser HTTP transport is not exercised by this test.

A new direct Chromium loopback attempt stopped at page.goto with net::ERR_BLOCKED_BY_ADMINISTRATOR. Do not circumvent that restriction or treat it as an app regression. Unverified new browser test was not included. The initial combined browser/restart selection was timed out; completed individual runs above are reported separately.

## Remaining blockers

Full suite collection actually failed on missing youtube_transcript_api and yt_dlp. Fresh git clone failed DNS and pip download of faster-whisper returned no matching distribution. PyAV, Faster Whisper and Ollama unavailable; no native inference. Actual independent qualification job 159155250758 logs again returned HTTP404 BlobNotFound. No blind hosted rerun. Full test synchronization, native speech and bilingual quality, live provider acquisition, direct browser HTTP, and packaged installation/whole-machine resources remain open. No gate weakened or closed; version 0.3.0. All metrics are scoped process/test measurements, not release resource approval.
