# Offline bundle build publication — 2027-01-01

## Basis and recovered source

Verified open draft PR #2 at feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7 and cumulative parent 1782e405206ab2f202dd2481a7d9ee3e34698eae (219 ahead, zero behind). Read V1-RELEASE-GATES.md, including the actual acceptance-gate table and evidence rules, and the parent's bundle extraction record. The previously missing user-supplied source archive was located in the Library by ZIP inventory, not semantic search: links-source-149986a.zip, 46,007,793 bytes, SHA-256 0d26b2b12bf9f63b8dfcd1b31896458c3d1a7721dad730813aaa78feae9982a0. Its source root is 149986a900eb08ef6ac1b7480ac434b1ad2a2a45 (58 commits behind parent, zero ahead). Updated the recovered linux_bundle.py with exact parent source blocks; the full reconstructed file's Git blob SHA matched GitHub: 53ceba038c264fc467c0a0ee03589ba07dfa0619. This is a complete module rather than an extracted-function approximation, but not a full exact-head application checkout.

## Reproduced defect and correction

The builder opened the final output immediately and unconditionally unlinked that path on a write failure. A competing file or symlink could be removed; a successful writer could falsely return success after its original output had been replaced. The new builder stages the ZIP in a private same-filesystem sibling, verifies the original staging directory and file identities, and publishes only after ZIP closure. Linux renameat2 with RENAME_NOREPLACE is reused; if unavailable, atomic hard-link publication is used for regular archive files. Neither operation overwrites an existing destination. No check-then-replacing-rename fallback for regular archives. The prior directory-publication fallback and bundle format, wheel digest and source commit checks remain unchanged. Cleanup only unlinks an owned staged file and removes an empty owned staging directory; never recursively removes staging content or deletes the requested output on failure.

If the output filesystem supports neither operation, publication fails explicitly; it must not overwrite data to accommodate that filesystem. A hard interruption may leave private staging artifacts. These checks do not defend against arbitrary same-user adversarial races or mutation after publication.

## Actual verification

Linux Python 3.13.5, FFmpeg 7.1.5, actual Git fixture commits, ZIP archives, rename and hard-link operations, venv creation, local pip installation and subprocess import. Parent: the initial seven regression cases yielded 1 passed, 6 failed in 1.32 s (partial archive visible, two sentinel losses, three missing expected rejections). Candidate: all equivalent controls pass plus forced hard-link fallback controls and actual build → checked extract → offline install → import of the owned probe wheel (42). The installed environment is a miniature dependency fixture, not the native application.

Candidate command:
```
python -m pytest -q tests/test_bundle_build_publication.py tests/test_linux_bundle_build_integrity.py tests/test_bundle_inventory_preflight.py tests/test_linux_bundle_member_integrity.py tests/test_bundle_lzma_integrity.py tests/test_bundle_stream_integrity.py tests/test_offline_install_interruption.py tests/test_linux_bundle.py --tb=short
```
117 passed in 68.78 s; /usr/bin/time wall 71.58 s, peak RSS 214972 KiB, exit 0. Six prior test files had exact parent Git blobs. The inventory fixture was initially from the recovered archive; restored its two added ZIP64 tests, confirmed exact parent blob 8040d1b67e73eda65f04d8fff9faad4e9d992711, then reran that file: 13 passed in 0.81 s. Total 119 distinct passing cases across the two executions (13 new), not a whole-app result.

Tested production Git blob: 0180cc0f2e31ac306758b32b496db18eb327e20a.
Tested new test Git blob: f78a59f678a271f4f974aa239ba127643c24028a.
Both created GitHub blobs returned matching SHA.

## Remaining blockers and next priority

Local direct git ls-remote still failed DNS resolution for github.com. Official PyPI lists faster-whisper 1.2.1, but a fresh pip download returned no matching distribution; av, ctranslate2, onnxruntime, tokenizers, faster_whisper and yt_dlp remain absent. Hosted job 159155250522 logs again returned HTTP404 BlobNotFound on this run. No redundant hosted execution was dispatched. The recovered source archive now enables more complete exact-module and integration recovery than semantic archive search, but native speech, full latest-tree integration, packaged full-dependency installation, English/Greek semantic quality and whole-machine fit remain unqualified. Version stays 0.3.0; no release gate weakened or closed. Continue from this checkpoint or a newer verified descendant, not the old archive.
