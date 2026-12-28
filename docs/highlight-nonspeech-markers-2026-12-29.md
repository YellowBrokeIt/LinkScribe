# Non-speech highlight markers — 2026-12-29

Parent cumulative checkpoint: 638766d7863d6a647b046ada951d5873f4360d00; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Version remains 0.3.0.

## Defect and correction

The selector normalized Greek final sigma to sigma but matched the unnormalized noise marker, treating [θόρυβος] as spoken text. It also treated adjacent known non-speech markers as spoken text. Both are directly reproducible with source segments; no fresh native inference is claimed. Scan complete sequences of known markers, preserving actual speech, unknown text, source fingerprint and timestamps. Iterate tokens without a repeated-match array. Preserve previously admitted version-1 marker-only excerpts for compatibility; newly generated highlights correctly report no spoken text. Existing source binding and size/count limits remain intact. An empty-speech notice cannot coexist with an excerpt. This is classification of explicit transcript text, not acoustic speech detection.

## Verification

Recovered Dec 24 source archive from artifact 17728649153, nested SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc (source 4fd493d84dce8eeb241f908f851e5e0c1633604e). Reconstructed exact current source_highlights.py (parent blob 1abff52cbde71e464d3d408fb76296b96a5d0b40). All eight existing targeted test files match their current published blobs. Historical library.py (4abfb830b020d2de3c81bfb78f7480138370e9a1) and library_backup.py (e3bec7cfb20b5fcc6e5439501119f9fa130e1619) are not the current cumulative versions, so the real SQLite/ZIP restore test is limited to that combination.

New regression: parent 8/20, candidate 20/20. Combined command:
python -m pytest -q tests/test_highlight_nonspeech_markers.py tests/test_source_highlights.py tests/test_highlight_closing_context.py tests/test_highlight_count_context.py tests/test_highlight_middle_context.py tests/test_highlight_notice_integrity.py tests/test_highlight_priority_rescue.py tests/test_highlights_context_memory.py tests/test_highlight_read_damage.py --tb=short
Result: 114 passed, 24 subtests passed in 3.77s. Real SQLite backup and restore preserve both old and newly generated results; repeat restore imports zero duplicates. Synthetic 60,000-marker sequence and a spoken tail tested. Changed tested blobs: source_highlights.py bf0a712af8fb1fb62f166d37d2b80b21ec00b4f4; tests/test_highlight_nonspeech_markers.py 867b0155391eee499bebdc608e041bf651fd45d8.

## Limits

Renewed hosted job log 159211952554 request returned HTTP404 BlobNotFound. Local Git DNS unavailable; faster-whisper, PyAV and yt-dlp unavailable locally. System Chromium launched but even data URL navigation returned ERR_BLOCKED_BY_ADMINISTRATOR. No fresh native ASR, provider, generated-text, browser or packaged installation qualification. No release criteria weakened or closed; continue cumulative source integration and native qualification.
