# Atomic job export replacement — 2026-12-09

Parent: `81b39e96b76c88792e0a6b715d22b3cffc61343c`. Existing on-disk diagnostic exports were written directly to predictable names, following symbolic and hard links and truncating prior ZIPs before successful completion. This is especially relevant to reused directories during restart recovery.

Each export now writes to an exclusive temporary file in the same directory, closes it, and replaces the destination only after successful writing. An already redirected job-directory entry is rejected before generating exports. The existing ZIP stream, exported content, library-save order, API and supported workflows are unchanged. Temporary files have restrictive default permissions.

## Verification

Local Linux filesystem tests with the exact production export-writing function and compressed ZIP writer; only content generation, library save and result publication were controlled. Parent 1/7, candidate 7/7. Four real symbolic/hard-link destination tests previously overwrote disposable external recordings; the replaced workdir was also followed. A simulated ZIP write exception previously truncated a retained archive; the corrected implementation retained it and removed the partial temporary file. Ordinary replacement and real ZIP member readback passed. Test blob `b31c1eb92f3193761964832541efbae64ff7c28f`; extracted parent/candidate function blobs `9e21796a2f813a5068ce9e8f622d200b63ce6dbe` and `18964fb744651e55e41070a8f46c818966b3d11e` respectively.

This is per-file atomic replacement, not an all-export transaction or power-loss durability guarantee. No protection against concurrent parent-directory replacement is claimed; extra temporary disk space is needed for each replacement. Windows and full application integration remain unverified.

Parent push workflows 48227665955, 48227666018, 48227665978, 48227665991, 48227666024 all failed; platform workflow returned null steps. Windows job 148043335723 log retrieval returned HTTP 404 BlobNotFound. Local Git DNS and native media dependencies (av, yt_dlp, faster_whisper) remain unavailable. No manual hosted retry. Actual model/provider quality and release gates remain open; no acceptance requirement changed.
