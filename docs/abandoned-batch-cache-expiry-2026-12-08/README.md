# Abandoned batch cache expiry — 8 December 2026

Parent: fda71ebe7ccedbfb9245ea14c82ccfa378e0a8a7. In the existing failure path, the parent can become terminal before later children start. Those children have no finished_at, so the existing expiry loop drops the parent but never evicts those job objects or their temporary directories during later requests. This can retain media or memory across repeated failures until process restart.

The existing one-hour cache TTL now expires abandoned children with their terminal parent on the next cleanup call. A parent is not expired if still queued/working or if any of its children owns media cleanup. Normal standalone expiry and the strict TTL boundary remain unchanged. The SQLite journal, saved transcripts and ZIP reconstruction are not modified; this only releases transient caches. No new background timer, provider access, media processing or release policy change.

## Local verification

Python 3.13.5, pytest, real temporary directories and actual extracted Job, Batch and _cleanup_expired definitions. Parent: **0 passed, 6 failed**. Candidate: **6 passed**. Cases cover abandoned queued/working children, terminal parents, active parents with stale timestamps, deferred cleanup ownership, repeated cleanup, exact TTL boundary and unrelated standalone jobs. Files are created and removed by the real shutil implementation, not a deletion mock. Test SHA-256: 131ed61d944b0b2794fe6c700e7d84376ff174c1f9e2264e589e22eabf9dc509; tested Git blob aff02c92e9d3a8e1e20e1f62c3e326c6e5101034. Extracted source fingerprints match the fetched parent and candidate replacement (FNV-1a: Job e4a2124e, Batch b94ab7dd, cleanup parent 827f5977, candidate f58a3b55).

This is a focused filesystem/cache regression, not a full app, concurrent live media, or SQLite/export integration test. Deletion remains best-effort and request-triggered; this does not repair directories already orphaned across previous process restarts. No resource-cap gate is closed.

## Hosted blocker

All five exact-parent push workflows failed (48152290269 browser, 48152290405 independent QA, 48152290196 artifacts, 48152290164 live sources, 48152290136 platform). The platform jobs returned null steps; macOS job 147782307432 log retrieval returned HTTP 404 BlobNotFound. No executed test traceback was available to diagnose. Direct git ls-remote failed DNS locally; av, yt_dlp and faster_whisper are absent. No manual hosted retry. Full application verification and actual model quality remain outstanding. Version 0.3.0 and acceptance gates unchanged.
