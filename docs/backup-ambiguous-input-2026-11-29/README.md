# Reject ambiguous and malformed backup inputs — 2026-11-29

Parent 7b8e4087ee1e11f1c8f2778bb6f2255e9b5ee338; draft PR #2; application remains 0.3.0. Read V1-RELEASE-GATES.md and the latest library-revision-clock evidence. Parent PR platform run 46201456503 completed successfully.

## Defects and correction

Actual multipart restore of checksum-valid JSON with duplicate object keys silently selected the last value. This included manifest version, payload version, record title and segment start. Two malformed ZIPs with invalid UTF-8 names in central and local headers returned HTTP 500 instead of a validation response. A ZIP containing a NUL-suffixed manifest filename was accepted because Python's ZIP reader truncated the name. The corrected parser rejects duplicate keys recursively, rejects normalized/truncated ZIP member aliases, and maps invalid ZIP filename encoding to the existing 400 response. Valid version 1 and 2 archives, existing compressed/expanded limits, checksum validation, exact normal member names and non-destructive restore behavior are unchanged.

## Local verification

Recovered actual source from artifact 15278988794 (2ee8bdd). Parent library_backup.py blob 55b3ce7403a1835f6f0436a8653eb05307003655 matches the recovered file, and the four named backup suites below match parent blobs. Surrounding application files are from the earlier artifact, not the entire exact current tree.

Seven newly added real HTTP regressions failed before repair: five unexpected HTTP 200 responses (four duplicate-key inputs and one NUL alias) and two HTTP 500 responses. After repair each requires HTTP 400, confirms no partial import and existing Greek record unchanged, then restores two valid records and downloads a backup successfully.

    python -m pytest -q tests/test_backup_ambiguous_input.py tests/test_backup_validation.py tests/test_streamed_backup.py tests/test_restore_upload_stream.py tests/test_backup_download_stream.py tests/test_highlights_integration.py

70 passed in 1.66 seconds. Real SQLite, HTTP, ZIP, checksum and existing highlights tests. Both new Git blobs match the locally tested files: library_backup.py 98a0a55f700900195fc6d4faed3eae72c87e55f7; tests/test_backup_ambiguous_input.py 0fda39116c87ffc9749dfe5341af1f873a6d870e.

No hosted rerun was requested manually. Full exact-current-source hosted verification is still required. This does not approve translation/speech/summary meaning, actual provider access or whole-machine resource gates; no new inference was performed. Existing release gates remain unchanged.
