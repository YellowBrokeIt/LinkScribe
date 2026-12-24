# Export write integrity — 24 December 2026

Parent: 6d99a9d6fb10552128c003d5198d20db5966141b; draft PR #2 head: c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Latest continuation: #8028018513. Read the acceptance table and evidence rules.

A short or zero write to an ordinary cached export or a ZIP stream could be treated as success. The candidate checks write return counts before atomic replacement or successful transcript ZIP generation. Existing destination remains unchanged when a write fails; temporary file cleanup is retained. The wrapper delegates seek/tell/flush and leaves ordinary output unchanged. This scope covers cached transcript exports and direct transcript ZIP generation, not separate batch/backup ZIP writers.

Local isolated production-function harness with real temporary disk files, Python zipfile, and fault-injected short/zero writes. Parent: 1 passed, 11 failed (0.12 s); candidate: 12 passed (0.05 s). Tests: tests/test_export_write_integrity.py. Normal ZIP verified by CRC and both member bytes; identical parent/candidate ZIP SHA256 a769084e438d90a934077c34de3b852f50288641db398fe7b6f7f9b24c82d16b. Local exact parent and candidate function Git blob fingerprints and exact test blob matched GitHub. Not a real disk outage or full application test.

Git DNS unavailable locally; yt_dlp, av and faster_whisper absent. Exact integrated-head four push workflows still failed; public GitHub status operational, no confirmed repository runner recovery, no repeated costly dispatch. No fresh native ASR/model, provider, semantic, speaker or whole-machine resource verification. Keep version 0.3.0 and all release gates unchanged.
