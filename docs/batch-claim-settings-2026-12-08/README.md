# Batch claim settings admission — 8 December 2026

Parent: 1b45d23b33ad514068bdd4b9f817f50540888a53. The preceding journal admission fix checked
item display metadata and parent state but not the durable settings at worker
claim time. After a valid initial read, malformed JSON, ambiguous keys,
invalid TEXT or a BLOB in the parent settings still allowed a queued/working
item to be claimed and its journal fields rewritten. Startup validation alone
does not protect a worker already holding a settings snapshot.

The candidate shares the existing options decoder between history reads and
new nonterminal claims, rechecking inside the existing BEGIN IMMEDIATE
transaction. It does not substitute defaults, change the settings schema,
or reject an acknowledgement of work already in flight solely because the
settings later became unreadable. Terminal claims remain read-only.

Local Python 3.13.5/native SQLite regression: **3 passed / 43 failed at parent;
46 passed at candidate** (0.61 s candidate). The test matrix exercises queued
and working states across UTF-8/UTF-16LE/UTF-16BE, invalid UTF-8 TEXT, malformed
JSON, nested duplicate keys, BLOBs, nonobject and deeply nested inputs, raw
journal preservation, independent healthy claims and terminal error
acknowledgements. Exact extracted production function fingerprints were
matched against fetched parent/candidate source; the minimal local library
harness supplies a SQLite connection, transcript table and duplicate-key
rejection. This is not a full app or actual concurrent-worker test. Valid but
changed settings, semantic validation of a valid JSON object, cancellation of
in-flight media, and cached-status presentation remain outside this correction.

All four exact-parent push workflows failed. The platform run
[48129661384](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/48129661384)
has three jobs with null steps; Ubuntu job 147702099088 log retrieval returned
HTTP 404 BlobNotFound. Local direct Git DNS resolution also failed, and
yt_dlp, faster_whisper and av are not installed. No manual hosted retry.
No release gate closed or weakened. Version 0.3.0 remains unchanged.
