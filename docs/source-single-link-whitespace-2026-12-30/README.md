# Single-link paste admission — 30 December 2026

Parent 4565db559bf7aa55dc5edb42b9de47571c37538b; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read the release gates and continuation #8212326948. Parent review branch is 152 ahead and zero behind the draft feature.

Actual Python 3.13 regression: a single-link field accepted a URL followed by a second link or prose when the whitespace occurred in a query or fragment that canonicalization discarded. Eight cases unexpectedly succeeded across the three supported providers, including nonbreaking spaces. Reject embedded raw whitespace after trimming outer whitespace. Existing percent-encoded/plus query values, canonical host/path identities, and provider access policy are preserved. No new provider or network access.

Recovered historical artifact 17728649153; outer SHA256 25a690b37fc0d68bcd4a869645a1e4ed585d7e182344666dec5aa866ed8247a4; inner SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc. Reconstructed exact current sources.py (Git blob feba7f40fdb27356032b66cbb744aac8b18ce3a4). Parent new regression 7 passed / 8 failed; candidate 15 passed as part of 67 passing tests (1.06 seconds). Three maintained source parser test blobs matched current parent exactly. Local candidate sources.py f75651ef6f9153376c7b92e514aef46296e1a916; new test f3f8a63f7b9b0b80bfec7ec615181cf481387001. Tests do not retrieve video.

Direct Git DNS resolution failed again; current feature archive job 159155250017 logs returned HTTP404 BlobNotFound. Native PyAV, faster-whisper, CTranslate2, yt-dlp and ONNX Runtime absent. Historical surrounding runtime, no fresh native inference, full app or browser verification. No redundant hosted execution, gate closure, model change or release approval. Version remains 0.3.0.
