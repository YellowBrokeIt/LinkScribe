# Backup ZIP header agreement — 24 December 2026

Parent: e711c3d732632c52d23cc2037eae68083a809c1f. Draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7; prior continuation #8031163693. The isolated parent is ten commits ahead, zero behind.

The existing DEFLATE reader checks local/central compression method and flags, but the STORED branch returned before these checks. Python's standard reader accepted otherwise valid bytes when the local header alone claimed encryption, a data descriptor, UTF-8 flags or a different compression method. Reproduced on actual ZIP bytes, including both archive members.

Move the existing header check ahead of the STORED path. Standard ZIP validation, CRC, size bounds and strict DEFLATE behavior are retained. Legitimate archives with data descriptors, both supported codecs and bilingual payloads are tested. No backup format, accepted codec, limits or gate changes.

## Local verification

Parent: 12 passed, 8 failed (0.11 s); all failures were DID NOT RAISE BackupError for STORED mismatches. Candidate: 20 passed (0.07 s). Real Python stdlib ZIP files in memory, both codecs, two members, four local flag/codec mutations, valid ordinary and descriptor archives with a bilingual payload exceeding one expansion chunk. This tests the exact extracted production reader rather than full HTTP/SQLite restore. Parent/candidate reader Git blob hashes 2404511968ee4bf72c180c31aa6bd36a4c928b65 / 7d59ae0f1e96cfd13b06271caf7ddea663e33940; test blob a6b9ece2a5915f496f7fba19dc7aacafa7c34efd; confirmed by GitHub blob creation matching local hashes. No native inference or full restore/restart claim.

Direct Git DNS unavailable. Exact draft-head push runs 51499765913, 51499765877, 51499765900, 51499765927 still completed/failure. Public GitHub status reports no incidents on 24 December; no repository recovery verified. No redundant hosted retry.

Version 0.3.0; no release gates closed. Full app, fresh native inference, provider access, semantic/speaker accuracy and whole-machine resource qualification remain outstanding.
