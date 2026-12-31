# Library preview fidelity — 2027-01-01

## Baseline and acceptance

Read docs/V1-RELEASE-GATES.md (blob 939a41ba141f53b354abf9daa5e8012d5be1564b), including the explicit gate table, and docs/delete-atomic-receipt-2027-01-01.md. Draft PR #2 remains c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Cumulative review parent aba23e2376411901d50b22fc1a9e90eeecd31966 is 39 commits after the uploaded archive base 149986a900eb08ef6ac1b7480ac434b1ad2a2a45. No gate, provider, default or version change.

## Reproduced behavior and correction

A real FastAPI library request against SQLite returned an incomplete preview for a saved transcript containing an embedded NUL. For example, searching for ΚΑΛΗΜΕΡΑ or follow-up returned the matching record but the preview was just Greek intro. A leading NUL could make the preview empty. The full text, search and original record were intact. SQLite's TEXT substr stops at NUL.

Project the first 180 Unicode code points in the existing decoded/recovered cache paths instead, keeping ordinary matching, lazy source recovery, placeholder for unreadable source/cache and the preview length bound. This is a preview fidelity correction, not a change to subtitle restrictions. The two preview callbacks avoid handing the whole decoded preview value back to SQLite. The search callbacks and stored data are unchanged.

## Local verification

Recovered user source ZIP SHA-256 0d26b2b12bf9f63b8dfcd1b31896458c3d1a7721dad730813aaa78feae9982a0. Exact parent app.py, library.py, sources.py, source_highlights.py and asr_coverage_review.py reconstructed and verified by Git blob identity; other runtime files remain older archive versions, so this is not exact whole-tree qualification.

Real HTTP requests with TestClient and on-disk SQLite, UTF-8/UTF-16LE/UTF-16BE, leading/interior NUL, supplementary Unicode, fallback from an unreadable cache, normal bounded preview, Greek and English search and unchanged raw source/preview cache/revision rows. Parent 3 passed/12 failed, 0.90 s test time, 148900 KiB peak RSS. Candidate 15 passed in 0.91 s; wall 4.00 s, peak RSS 148672 KiB.

Initial archive regression selection returned three failures because an old title-phrase fixture still expected ordinary title whitespace search not to match. Synchronized the already-published parent fixture (blob 51dc2fe3250363b0383d25f94d7073fdddac5a4d); it is not changed in this commit.

Combined command:
```sh
python -m pytest -q tests/test_library_preview_nul.py tests/test_library_paging.py tests/test_library_title_phrases.py tests/test_library_source_link_search.py tests/test_library_segment_phrase_search.py tests/test_library_search_cache_damage.py tests/test_library_search_windows.py tests/test_library_unicode_search.py tests/test_library_greek_tonos_search.py tests/test_library_greek_search_fold.py tests/test_library_translation_search.py --tb=short
```
294 passed, 3 skipped in 12.26 s; wall 15.52 s, peak RSS 189800 KiB. These are test-process measurements, not whole-machine or transcription limits.

Exact tested candidate blobs:
- library.py: 4c9705b37b0d110d08880c79c1da43b1a5f25700
- tests/test_library_preview_nul.py: 05787d8ece2446ff9ef2c04c17953316c18f871b

## Blockers

Fresh Git clone failed DNS; fresh faster-whisper package download returned no matching distribution. Actual independent qualification run 51499765900 has failed API/fresh Linux jobs, skipped real speech and Ollama jobs, no artifacts; job 159155250758 logs return HTTP 404 BlobNotFound. No blind hosted rerun, no native inference or full browser/installer qualification claimed. The next work remains complete runtime reconstruction, fresh bilingual ASR/AI, actual link and batch, browser and installation/resource qualification. No release gate closed; version 0.3.0 remains.
