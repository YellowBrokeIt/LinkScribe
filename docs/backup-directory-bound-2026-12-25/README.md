# Backup ZIP central-directory bound — 25 December 2026

Parent: b6a9b3da0a9f7a73b35264f393c62a493eecf005; draft head c7d4f84478a0a70a7ed22924048cf0a30544b9f7; prior continuation #8046696504. Parent is 20 commits ahead and zero behind the draft.

Problem: ZipFile constructs an object for every central-directory entry before the existing two-member check. A small archive with 20,000 empty entries consumes disproportionate memory even though it cannot be a valid LinkScribe backup. The preflight uses CPython's existing ZIP trailer parser, checks the declared count and bounds the central directory to twice the maximum possible central entry length (46 + three 16-bit length fields). The existing member-set, codec, CRC, size, SHA-256, JSON, staging and transaction checks remain unchanged. The declared count alone is insufficient; a forged count is covered by the byte cap and existing member-set check. Incorrect declared entry counts are rejected earlier.

## Local verification

Python 3.13.5, exact extracted production restore entry path through ZIP parsing (not the whole application). New tests: parent 5 passed / 3 failed; candidate 8 passed. Real ZIP files; valid two-member ordinary archives, maximum-size metadata and forced local ZIP64 members reach the unchanged parser and pass CRC tests. Small forged count and invalid trailer are rejected. This does not constitute a complete backup/restore or archive-wide ZIP64 end-record integration test. The tests use a constructor spy for the early-rejection requirement and a sentinel after the actual parser for valid archives. Test SHA-256 8ca0fa6b9870a0366b630b8427b08eb387c1520e86bdff43df236de44cbbbc3f.

Separate one-run tracemalloc probe: 20,000 empty members and forged count of 2; parent ZipFile construction + member check 10,890,391 bytes peak Python allocation, 0.7608 s; candidate preflight 797 bytes, 0.0001 s. Input bytes constructed before tracing. These are isolated parser measurements, not whole-process RSS or full restore throughput.

Private CPython zipfile trailer helper/indices are intentionally reused to match the actual parser; only Python 3.13 tested locally. Cross-platform and other supported Python versions still need verification.

## Remaining verification

Direct Git DNS unavailable; AV, Faster Whisper and yt-dlp not installed locally. Actual Ubuntu job 159211952554 log retrieval on this run returned BlobNotFound/404. Public Actions status operational on Dec 24; repository-specific recovery unverified. No redundant hosted retry. Full backup/restore API and browser, real provider/media/model execution, accuracy and whole-machine limits remain open. No acceptance gate weakened or closed; version 0.3.0.
