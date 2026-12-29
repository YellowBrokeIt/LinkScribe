# Portable speech cache inventory stability — 2026-12-29

Parent cumulative checkpoint: bcc25678e870713cc0e6b551a17fef4e2c1dbb6d. Draft PR #2 feature head: c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Latest continuation record and release gates reviewed. Version remains 0.3.0.

## Reproduced defect and correction

A portable cache verification accepted files that had been removed, replaced, overwritten or redirected through a symlink after their checksum passed; it also accepted a newly added member or changed manifest while hashing later weights. A copy could therefore report success with an invalid destination.

Capture regular-file metadata before hashing (device, inode, size, modification and change time), recheck the complete inventory and those identities plus the manifest after hashing. Preserve the existing digest, exact Hub reference and symlink checks. A failed new copy uses the existing cleanup path; verifying an existing cache remains read-only. This is a bounded point-in-time consistency check for ordinary concurrent mutation, not a filesystem transaction or a guarantee against malicious racing writers. No extra model-weight read is introduced.

## Local verification

Exact parent source blob 5976e3107f0411ecad8e3ddab5972b70303dfd3d; prior tests 2d8d0ad904cf7c34a07a52efba06f419f475f3e0 and 7e5a81030c4d0a7e163aeaa73ee871f1c1ae9d26. Recovered files matched all Git blob identities.

Candidate source 1a3c0ee0259bca2c0e5099745abdde67829ab7b7; new regression b30de985d358aeb1b0718d721c5fc8de778c040e.

- Parent: 4 passed, 7 failed (all failed with DID NOT RAISE).
- Candidate: 11/11 new cases pass; combined exact prior and new tests 83/83 in 0.65 seconds on Python 3.13.5.
- Actual filesystem copy, same-size atomic replacement with preserved mtime, symlink, removal, manifest overwrite, inventory addition and cleanup; actual installed Hugging Face Hub 1.16.1 offline resolution for all four aliases. Synthetic model bytes and controlled mutation, not native inference.

Command: python -m pytest -q tests/test_speech_cache_stable_inventory.py tests/test_speech_cache_resolved_identity.py tests/test_prepare_speech.py

## Remaining limitations

Git clone DNS failed again; faster_whisper, ctranslate2 and av absent. Cumulative job 160112353523 log retry returned HTTP 404 BlobNotFound on this run. No redundant hosted execution. Native cross-platform behavior, actual model quality, full application/browser/provider qualification and packaged installation remain unverified. No model or provider policy, release gate, acceptance threshold or version changed.
