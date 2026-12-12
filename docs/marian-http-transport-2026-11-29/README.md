# Marian HTTP transport failures — 2026-11-29

Parent: 2c4d81d32b33f5fa3db1552ea388639fc5f4d7a7. Draft PR #2. Read V1-RELEASE-GATES.md and batch-archive-fixture-repair-2026-11-29/README.md. Prior hosted test run 46289080458 completed successfully.

A real loopback HTTP server returned a truncated chunk and an invalid chunk-size line. urllib raised http.client.IncompleteRead, outside the previous OSError/TimeoutError handler. This escaped the actionable TranslationError download contract. Catch HTTPException at the existing download boundary, retaining the underlying cause and existing message. No checksum, size, model identity, setup or release-gate changes.

Python 3.13.5, isolated exact production download function and exception class, real urllib HTTP requests and filesystem writes: before 2 failed / 2 passed (0.19 s); after 4 passed (0.10 s). Both malformed chunk cases now give the controlled error and permit a fresh successful request with verified bytes. Short Content-Length remains rejected by checksum; valid chunked response retains exact bytes. No model downloaded, no native inference or full app verification; the local server uses small synthetic payloads. The existing prepare_model temporary-directory cleanup remains unchanged and was not exercised here.

Exact test blob verified against local Git hash: 04aa4b147a93d78380700377a7579f812062e632. Exact corrected download function (including final newline) blob verified against local Git hash: 934e80c12cd169a6303d449933cb69d7a54a60cf.

No version or acceptance changes. Full hosted verification remains required; meaning, provider availability and whole-machine resource gates remain open.
