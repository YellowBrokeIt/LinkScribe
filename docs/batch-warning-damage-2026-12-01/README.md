# Saved batch warning isolation — 2026-12-01

Parent: 7a49f5fe9c87f3d15f538d9241ad9a154f46fc21. Draft PR #2. No release.

Read the release gates and the parent's batch archive evidence before work. The exact parent has no PR-triggered workflow runs returned by GitHub; its previous checkpoint deliberately skipped unrelated inference. The preceding fbbb921 actual language failures and all outstanding gates remain as recorded. No new language model execution or quality result.

## Reproduction and change

Both saved batch history endpoints call library.get_processing_warnings for completed items. A malformed processing_metadata value could abort the shared query or return an unpaired surrogate that cannot be serialized to UTF-8. Reproduced using real SQLite WAL files and the repository's exact three relevant function bodies (_connect, _transaction and get_processing_warnings), extracted from library.py. Direct checkout from the local runner was unavailable (DNS failure). This is focused SQL/function verification, not a whole-app or HTTP/browser test.

The dedicated warning-reader connection now decodes SQLite TEXT with surrogateescape so a bad value cannot abort fetchall. Each metadata object is validated for readable JSON and warning-list shape. Invalid Unicode warnings are omitted from this read projection with an explicit diagnostic; valid warnings on that record and on other records remain available. No database or journal updates occur. Genuine SQL failures still propagate and the connection still closes. Legacy empty metadata behavior, valid UTF-16 BLOB/database reads, filtering duplicate/blank/nonstring warnings and chunked read snapshots remain supported.

## Local verification

Final regression file: tests/test_batch_warning_damage.py. Python pytest 9.0.2 / SQLite 3.46.1.
- Parent exact functions: 9 failed, 4 passed.
- Candidate exact functions: 13 passed in 0.19s.
- Checks include malformed JSON, excessive depth/non-object, invalid BLOB and invalid SQLite TEXT, escaped lone surrogates, partial valid warnings, malformed list, 502 rows across two chunks, exact raw metadata preservation, unexpected SQL failure/connection cleanup, and valid Unicode compatibility.
- Local test file Git blob SHA: 3ccbcbaef2b4702d46c432cee6704d1f125f0bbb.
- The three extracted parent/candidate function bodies matched the repository-derived content fingerprints (FNV-1a 5d71b3ce / fce8b1ce). All other source is preserved.

Full repository, HTTP/browser and hosted verification are outstanding. No redundant costly AI jobs are requested by this narrow checkpoint. This does not repair underlying damaged records or approve bilingual output, provider access, ASR/speaker quality, packaged installation or long-recording resource fit. No acceptance gate weakened.
