# Ordinary phrase search across transcript whitespace — 24 December 2026

Parent: fa642e070460dfe9f5e8d3e542bcdf887849cc32; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Prior continuation #8037728640. Parent is 14 commits ahead and zero behind draft.

Actual regression: ordinary typed phrases fail to find imported/edited text with tabs, CRLF, repeated spaces and nonbreaking spaces. Both source and admitted saved translations call the same search helper. Ordinary single-space queries now match runs of Unicode whitespace in that helper, without allocating a second normalized body; escaped query fragments keep punctuation literal. Existing exact matches and explicit-whitespace query behavior remain intact. No changes to the title matching, stored records, preview, Greek accent rules, translation validation or target boundaries.

Local pytest on exact extracted production _plain and search helpers, actual SQLite callbacks and unchanged stored body: parent 16 passed / 24 failed; candidate 40/40 passed. Seven separators, English/Greek, decomposed accents, regex punctuation and negative controls. Parent and candidate harness Git blob hashes 1dfed957eed02656252ad326f9d3db407443edfd and 76b68990b1ddd55477093f3a6cd4509fe05eb2f7; published test blob c1f70862b8a3c3e90ae3b063617643ded2c5a131. These are isolated helper tests, not full library/API/browser/translation integration or measured whole-machine performance. No fresh native inference.

Direct Git DNS failed; AV, Faster Whisper and yt-dlp absent. Exact draft-head push runs 51499765913, 51499765877, 51499765900 and 51499765927 remain completed/failure. Unit Ubuntu job 159211952554 has no steps and log retrieval returned BlobNotFound/404; no application failure inferred from missing logs. GitHub public status reports Actions operational on 24 December but repository recovery remains unverified. No redundant hosted retry.

Version 0.3.0; no acceptance requirement weakened or gate closed. Full integrated application, fresh native inference, provider access, semantic/speaker accuracy and whole-machine resource qualification remain open.
