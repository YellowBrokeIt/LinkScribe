# Optional enhancement structure recovery — 2026-12-04

Parent 132acd122fa8ce81df1cc63ece1f781b88ef0be4; draft PR #2. Source recovered from exact candidate artifact 15819710803, workflow 47289150828, outer SHA-256 cf570a21e49d525ea869f84eb91c6d1fd9cbb687f807442b0ed6842b3b46ea08; manifest identity and inner SHA-256 a6268c99d75872bb2ac072ae97798203fcb06a6f97a3d7cf8f71e7669baf57a1 verified. Direct git access remains DNS-blocked.

## Production correction

The previous strict JSON decoder admitted valid JSON with invalid enhancement shapes or mismatched timestamps. Six new injected SQLite cases reproduce wrong roots, malformed child objects and time mismatches. Interactive reads now reuse the existing backup admission contract for each optional field independently. A structural failure withholds the invalid field, gives a specific warning, preserves the other enhancement and source, and does not change stored bytes. Original backup rules remain untouched. Existing archive and interrupted-batch tests now expect recoverable source records when only optional content has invalid structure; actual core damage still fails. Three older independent highlight/metadata test fixtures had empty translations and incomplete summaries; these are replaced with structurally valid fixtures, preserving their independent assertions. The export-selection fixture used chapter time 0 instead of its actual source start 0.0002; corrected to the actual start, preserving its export assertions.

Local parent focused 6/6 reproduced failures, candidate 117/117 focused tests passed. Expanded selected API, persistence, backups, batch, exports, warning, edit and restart suite: 488 passed, 1 deselected (missing faster_whisper in the native speaker test), 11.04 seconds. Earlier expanded run caught three export fixture failures; corrected fixture as above. No complete-suite or fresh model pass claimed. Actual local API/SQLite/ZIP tests verify source and healthy enhancement exports, damaged field warning, strict backup conflict and unchanged snapshots. The reused validator is imported lazily to avoid initialization cycle; per-read validation may add CPU cost on large recordings, not measured here. Invalid translation field still withheld as a whole; batch-history summary warning counts remain incomplete until detail/export. No database changes, model changes, access bypass or acceptance changes.

## Exact parent hosted outcomes

Platform 47289151117, browser 47289150929 and candidate archive 47289150828 succeeded. Independent QA 47289150909 failed. Actual translation and summary artifacts downloaded and digests matched (translation 15819634152, SHA-256 19121c4fefe4b68b408f4fa731a1b8b7ac4d4b3fde8f79e12a99a3b3d09a9b81; summary 15820890128, SHA-256 358b3cb1048546be2515fd0d883822f8c4751c3034632e5df7daca98eeee899e). Translation 6 automatic passes, 4 review, 2 errors; both errors explicit color substitutions, no semantic approval. Four short summaries structurally passed. Long English stopped on first map (28.04 s total), long Greek after 12 maps and first reduction (685.968 s), both due to possibly truncated notes at existing character limits. Original transcript/exports and reload checks passed in both failed cases; no successful summary or semantic approval. Actual integration artifact reports execution PASS, semantic unreviewed. Continue materially different bounded language approaches rather than rerunning the same failed experiments. No manual hosted dispatch or release gate closure.

## Tested Git blob identities

- library.py: c6c5f42d202d400cb0f5fed91292edee73eb9159
- tests/test_optional_enhancement_decode_damage.py: 4f613b63b32ae28d1c6e17c0e731295cf7d2cc21
- tests/test_batch_archive_render_damage.py: 8a19aa52bc0aae20820daa002bebb7dd28c0432d
- tests/test_batch_saved_record_recovery.py: 5568284adc0654dd01ec525584864e323b151853
- tests/test_highlight_read_damage.py: 738ab2e6c1311b7556ba10d849eed79527756c5b
- tests/test_batch_highlight_read_damage.py: eb4f11348d26de2ab9bc37e2c352a3d523211105
- tests/test_metadata_read_damage.py: cdcbdeaca352df53c37b0b92090f68c90d71defb
- tests/test_export_selection.py: ea0ae95603de56e8a04b8e8398301bb06b07a100

Version remains 0.3.0; provider access, bilingual/acoustic quality and whole-machine resource fit still open.
