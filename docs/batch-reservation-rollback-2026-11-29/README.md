# Batch reservation rollback — 2026-11-29

Parent cb8d68fc81474b12817eadc89a34cc7b92e61791, draft PR #2. Read docs/V1-RELEASE-GATES.md and docs/source-link-identity-2026-11-29/README.md before editing. Parent PR workflow 46228860255 completed successfully.

## Defect and correction

Directory creation and child reservations preceded the original exception handler. A second-child filesystem failure could strand a queued batch and its first child, consuming a queue slot indefinitely. SQLite errors escaped the handler too. Reserve inside the rollback boundary; clear only owned batch/child reservations, and return HTTP 503. Do not mark a journal entry that was never successfully created. Preserve the previous error-marking behavior after executor failure, and log only exception classes. The 429 capacity guard and normal journal-before-submit ordering remain unchanged.

## Local evidence

Reproduced the exact submit_batch, _new_job and _active_count function bodies in an isolated FastAPI Python harness, with controlled validation/parser/journal/executor boundaries and real temporary directories. SQLite failure used an actual connection to an unavailable database path. Before: three failures (parent directory OSError, second child OSError, sqlite3.OperationalError), one passing executor control. After: four passed in 0.22 seconds, including successful retry and an unrelated active upload sentinel. Python compilation passed in the isolated harness. The new test runs against the full imported app in ordinary CI; this run did not execute the complete application, real journal writes, browser or model inference. Tested test file Git blob 57e76b2d6e6320a4a3b6a15881f2dec5a51ea62a. Tested submit_batch decorator/function SHA256 292bed1709e49709c4346d10249500a83e929601416710878d24dbb0169d8a40 (including final newline).

A second journal failure while marking a rejected executor submission remains an unresolved durable recovery edge case; cleanup is best effort when the filesystem itself fails. No provider restrictions, quality thresholds or release gates changed. Version remains 0.3.0. Actual bilingual quality, summary fidelity, provider access and whole-machine resource measurements remain open.
