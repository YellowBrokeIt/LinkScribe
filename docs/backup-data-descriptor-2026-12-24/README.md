# Backup streaming data descriptor validation — 24 December 2026

Parent: f7133bc05942f165cb31cf86281605d697dbd510; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7; prior continuation #8034235019. Isolated parent is 12 commits ahead and zero behind draft.

The standard reader and existing bounded reader did not reject missing, truncated or contradictory data descriptors despite verifying the actual payload against the central directory. Validate descriptor CRC and sizes at the computed data end, limit reads to the next local header/central directory, and allow optional signature and ordinary/forced ZIP64 widths. The existing actual data checks remain unchanged. No general ZIP conformance claim.

Local Python stdlib ZIP and pytest on exact extracted production reader: parent 8 passed / 32 failed (DID NOT RAISE BackupError), candidate 40/40 passed; 68/68 combined with exact prior local-length tests. Both codecs, both member names, signed/unsigned descriptors, forced ZIP64, empty and multi-chunk bilingual payloads exercised. Parent/candidate extracted function Git hashes 759c1afa1f4033a4319af5a659662f650e4dcf93 / 8e42d31fbac2496fc16732de60602fe355fc90d8; new test dca39b8f9333ee4f1ff9effa0ea2498452b31832; prior test f98f740e3e3af6c9d5721d75871c1a09967b146c. No full HTTP/SQLite restore, native-model or platform-matrix execution.

Direct Git DNS unavailable; AV, Faster Whisper and yt-dlp absent locally. Four exact draft-head push runs 51499765913, 51499765877, 51499765900 and 51499765927 still completed/failure. Public GitHub Actions status operational on 24 December, not proof of repository recovery. No redundant hosted retry.

Version 0.3.0; no requirements weakened or gates closed. Full integrated application, fresh native inference, provider access, semantic/speaker accuracy and whole-machine resource qualification remain open.
