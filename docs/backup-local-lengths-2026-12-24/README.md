# Backup local checksum and size agreement — 24 December 2026

Parent: 9181202f9228d9cebb51ad3cc7d1dd5f8d34cbf9; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7; prior continuation #8032681745. The isolated parent is eleven commits ahead and zero behind the draft.

The standard ZIP reader validates actual data against the central directory, but accepts contradictory local CRC and compressed/expanded sizes when the local data-descriptor flag is absent. Reproduced using real ZIP bytes for both supported codecs and both archive members, including forced ZIP64 extra fields. The candidate verifies local fields against the central directory, resolving ZIP64 sentinel sizes from the local extra field. Descriptor archives still use central values and existing actual data checks; the descriptor itself is not newly validated.

## Local verification

Parent: 8 passed, 20 failed (0.20 s), all failures DID NOT RAISE BackupError. Candidate: 28 passed (0.15 s). Both supported codecs, ordinary and descriptor ZIPs, forced ZIP64 in both modes and a bilingual payload larger than one expansion chunk were exercised. Tests use exact extracted production reader with stdlib ZIP and pytest; parent/candidate extracted harness Git blob hashes debd1729f445854ade7927c6a21aef0be217d3b5 / b1bd2ba9f2d290265148c8eb981975f5184402d3, test f98f740e3e3af6c9d5721d75871c1a09967b146c. All matched connector-created blobs. No full HTTP/SQLite restore, native speech or cross-platform test claim.

Direct Git DNS unavailable; AV, Faster Whisper and yt-dlp not installed locally. Exact draft-head push runs 51499765913, 51499765877, 51499765900 and 51499765927 still completed/failure. Public GitHub status reports all systems operational and no incident on 24 December; this is not repository-specific recovery. No redundant hosted retry.

Version 0.3.0; no requirements changed or release gates closed. Full integrated application, native inference, provider, semantic/speaker accuracy and whole-machine resource qualification remain open.
