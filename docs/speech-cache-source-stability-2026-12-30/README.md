# Portable speech-cache source stability — 30 December 2026

Parent: cf8fb517a2a73d7c0d670ae213805ff5a51f7bcc. Draft feature head: c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES and continuation comment 8208763530 before choosing work.

Actual local filesystem regression: the existing copier accepted a model weight file changed while the earlier config was being hashed, and accepted a source member changed immediately after its copy. Both regular source files and normal Hub blob symlinks reproduced the problem. It also read source weights before rejecting an existing destination. Six new failing cases, two unchanged offline resolution controls passed.

Reserve the new destination exclusively before hashing. Freeze the complete source member and main-ref identities (lstat entry plus stat target), check the source inventory and identities after checksum capture and after copying. Retain the original SHA-256 destination verification and cleanup. This detects ordinary concurrent changes, not a guarantee against a malicious writer or a coherent but invalid preexisting model. The real Hub offline resolver finds the unchanged copied snapshots; no native inference was performed.

Recovered artifact 17728649153, source commit 4fd493d84dce8eeb241f908f851e5e0c1633604e. Inner archive SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc. Replayed distribution/prepare_speech.py splices from recovery manifest 274195c09ebbb389b6f147ff4ad5f915e982f3ec. Exact parent blob 1a3c0ee0259bca2c0e5099745abdde67829ab7b7. Recovered exact maintained fixtures 7e5a81030c4d0a7e163aeaa73ee871f1c1ae9d26, 88ebb6d6e8974d8667d9c3bee9e4c33337cc7550 and 9409dbc4ea392a5becc24a6a6287819a9c97779c.

Reproduction:

    python -m pytest -q tests/test_prepare_speech_source_snapshot.py
    python -m pytest -q tests/test_prepare_speech.py tests/test_prepare_speech_completeness.py tests/test_prepare_speech_source_snapshot.py tests/test_speech_cache_copy_integrity.py

Parent new tests 2 passed / 6 failed. Candidate 8 passed; combined 76 passed in 0.95s. Source blob b7669c4cad0ca2f0bedb65c752ee7182174b14b2, test blob b717b6c76ca5e41266bdbe7d70b2d685463e441b. Synthetic weights, real filesystem and local Hub resolver; no full model, packaged installation, or full application resource result.

Direct Git still DNS-blocked. The current feature archive run 51499765877 failed; job 159155250017 had no steps and log retrieval returned HTTP 404 BlobNotFound. Native speech dependencies and yt_dlp absent; the provider runtime test collection actually failed for missing yt_dlp. No new hosted rerun, no changed release requirement, version 0.3.0 remains.
