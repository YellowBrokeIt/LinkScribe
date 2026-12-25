# Cumulative retained-library HTTP recovery — 25 December 2026

Exact draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7; cumulative parent e18b6dd3952865afeef47e5e34974767bb0abee1 (37 ahead, zero behind). Read release gates and continuation #8068704941. Source archive artifact 17728649153 from 4fd493d84dce8eeb241f908f851e5e0c1633604e: inner SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc. Used GitHub compare patches from that archive to the cumulative parent, checked each reconstructed production blob against the exact compare SHA before writing:

| File | Git blob |
|---|---|
| app.py | 56bd58d0b8af99c38bae24c527ac0002668a61a6 |
| batch_store.py | d320af0a78b699ff265451b6edcf8a566da7d273 |
| desktop_launcher.py | bcb67acf8ee4f841edd188926c6f03984f22d7aa |
| distribution/linux_bundle.py | 5ce5525d89c7546c249e2b1b0cc2e94b1f3ce42b |
| runtime_check.py | 6989942d3bc85c0e48d221aa8fde2233ca0a6cfd |
| source_highlights.py | bd2ae574f9095c7142c7bcf63f9c15559a69030b |
| sources.py | 5d0ddc94e8e9ac084b844bdedc123a3af2e47708 |
| library.py | 872f86493b2f97f2fca1593bb8a361e190b0a569 |
| library_backup.py | ea8d58217f00c6980e06e68b5c4b1fbc251a23a4 |
| enhancements.py | e67718c8575ca67ed6bd376f1b4ee98e5d235037 |

All ten changed production modules match the cumulative parent, compile successfully; other production files have no compare delta from the recovered archive. The new replay is not a change to production behavior.

## Actual retained native output / real HTTP

Downloaded live-provider artifact 17623077062 (ZIP SHA-256 d7ec6c2874687d438be40b2a2a3c348b80c2478ee039ede7c88fe1dfcc3ca947, original database SHA-256 3824bb06ec34ebc2a9e6458839a136750d374444a43158ddbfe1371739093eef). Both actual 74-cue Dailymotion records, mixed batch including the actual failed YouTube request, source and warning snapshots loaded without synthetic provider/model stubs. The new replay uses a temporary copy and three separate Uvicorn processes (1712, 1729, 1746). Live HTTP verifies original record equality, batch history and warning/failed-source preservation, highlight generation and source binding, cross-cue phrase search, batch archive changes after generation, byte-identical batch archive and job history after process restart, two records restored into a separate database, duplicate restore imports zero, equality of all 14 restored exports (TXT/JSON/SRT/VTT/ZIP/highlight JSON/MD), Greek manual edit and search, edited speaker label in VTT, other record unchanged, SQLite integrity and original artifact digest unchanged. Replay completed in 7.10 s, GNU time maximum RSS 117144 KiB (not whole-machine simultaneous memory). Tested script Git blob 398d733fec4201e4f59589fe6b6b0e74109abac8. Run from repository root with PYTHONPATH=. python docs/cumulative-retained-library-2026-12-25/replay.py /path/to/artifact-17623077062.zip.

## Regression scope and blockers

On the exact reconstructed production source, 375 selected archived tests passed, 2 skipped, 24 subtests passed (9.54 s pytest, 12.59 s total, max RSS 186704 KiB). Selection: tests/test_app.py tests/test_backup*.py tests/test_batch_warning_damage.py tests/test_batch_warning_storage.py tests/test_library_translation_search.py tests/test_library_greek_search_fold.py tests/test_library_greek_tonos_search.py tests/test_highlights_integration.py tests/test_source_highlights.py tests/test_subtitle_literal_text.py. An initially broader archived-suite invocation reached 62% without failures but timed out; do not count as a complete run. New/changed maintained tests since the archive were not reconstructed in this run.

Rechecked job 160112353523: HTTP404 BlobNotFound at 15:15 UTC. No retry submitted. Direct Git DNS unavailable; local dependency download returned no matching av distribution; faster-whisper, CT2, PyAV and provider dependencies unavailable. Chromium launched but actual HTTP navigation returned ERR_BLOCKED_BY_ADMINISTRATOR; no workaround attempted. The replay is actual previously recognized source, not a fresh native inference, semantic evaluation, translation/speaker accuracy test, or full browser or installation gate. Library backup restores transcripts, not batch journal into the new database; batch recovery is separately verified by reopening the original database. No original data changed, no version or release criteria changed. Preserve cumulative candidate isolated until broader qualification; next recover the exact current maintained test deltas and native execution. 
