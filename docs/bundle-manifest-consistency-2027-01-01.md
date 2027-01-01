# Offline bundle manifest admission — 2027-01-01

Parent 144723047527a2de7364ad2f37a91300067439ce, review/recovered-runtime-integration-2027-01-01, is 202 commits ahead and zero behind draft PR #2 (c7d4f84478a0a70a7ed22924048cf0a30544b9f7). Read release gates and recovered-runtime-integration evidence. Recovered archive 149986a900eb08ef6ac1b7480ac434b1ad2a2a45 SHA256 0d26b2b12bf9f63b8dfcd1b31896458c3d1a7721dad730813aaa78feae9982a0 and applied the previous verified runtime overlay. Local parent distribution/linux_bundle.py Git blob 8160799dc8c2ef82250502366c16b87b7fce8b1a matches GitHub.

## Reproduced defects

The installed bundle verifier accepted duplicate manifest keys, a symlink to a manifest outside the bundle, and boolean format true as version 1. Wrong JSON shapes raised AttributeError/TypeError instead of a validation error. Opening a FIFO manifest blocked a real child until the 3-second test deadline. ZIP extraction and on-disk verification had different JSON admission rules. A shared bounded UTF-8 parser now rejects these cases; direct verification opens a no-follow nonblocking descriptor and checks that it is regular before reading. The existing target, inventory, file hash, ZIP integrity and offline dependency restrictions remain in place. Generated UTF-8 format-1 bundles remain supported; ambiguous JSON and nonregular manifests intentionally rejected.

## Verification

New tests/test_bundle_manifest_consistency.py (blob bb0fec8f9bb337cc86aef1cbd537fc748a215e69): parent 2 passed / 8 failed in 4.77 s. Candidate distribution/linux_bundle.py blob 61dbc2d8506805cda27f78929531a042b07105a4. Candidate 28 passed / 7 deselected in 5.63 s including real archive creation, extraction and malformed archive controls. Then run:

    python -m pytest -q tests/test_linux_bundle.py::test_actual_offline_install_and_existing_environment_preserved tests/test_bundle_manifest_consistency.py tests/test_linux_bundle_build_integrity.py tests/test_linux_bundle_member_integrity.py tests/test_bundle_stream_integrity.py tests/test_bundle_lzma_integrity.py --tb=short

76 passed in 26.40 s (30.30 s wall; peak RSS 210016 KiB), including actual venv/pip install of owned miniature wheel, preserving existing environment, and ZIP integrity. Existing selected tests are unchanged in the archive comparison. Before candidate, a separate package integrity and local-requirements suite passed 83 tests. These are scoped Linux structural/package tests, not complete application installation or resource approval.

## Remaining blockers

Full collection on reconstructed runtime and base test corpus collected 8224 tests but stopped on two missing modules (youtube_transcript_api, yt_dlp). Complete test synchronization is outstanding. Fresh pip download for faster-whisper, av, yt-dlp and youtube-transcript-api stopped at faster-whisper: no matching distribution. No new native inference or language quality claimed. Actual hosted qualification job 159155250758 log retrieval returned HTTP 404 BlobNotFound at 2027-01-01T01:20:35Z. No redundant hosted rerun. No version, default, provider policy or acceptance threshold change. No v1.0 gate closed.
