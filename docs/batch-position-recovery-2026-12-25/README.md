# Batch ordering metadata recovery — 25 December 2026

Parent: 6447e126239cf1b53874312e42e60bb612eb8156, cumulative review branch. Draft PR #2 head checked at c7d4f84478a0a70a7ed22924048cf0a30544b9f7. The source archive for 4fd493d (artifact 17728649153, inner ZIP SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc) was recovered; batch_store.py matches the current parent blob 93f2569e7669f63699e40d4d5937f034b5de051e. Library/application dependencies in this run were archive versions, not the full cumulative tree. Do not treat this as complete exact-head integration.

## Reproduction and correction

The 23 December actual live-source artifact 17623077062 (ZIP SHA256 d7ec6c2874687d438be40b2a2a3c348b80c2478ee039ede7c88fe1dfcc3ca947) contains a genuine mixed Dailymotion-success/YouTube-failure SQLite journal. The original DB SHA256 is 3824bb06ec34ebc2a9e6458839a136750d374444a43158ddbfe1371739093eef. It passed SQLite integrity_check; corruption was deliberately injected ONLY into a separate copy. Casting FF to TEXT in the failed item's position made both get and recent raise OperationalError: Could not decode to UTF-8 column 'position'. The parent also returned noninteger/negative positions without a warning. The new read projection accepts only nonnegative SQLite integers, places unadmitted order metadata last with an explicit warning, preserves the existing status/record pointer, and refuses claim/acknowledgement of the damaged item without changing the row. This does not reconstruct the lost ordering, and does not address otherwise invalid IDs or positive out-of-sequence integers. The actual saved Dailymotion record's 74 cues matched the original artifact, the failed item remained failed, history remained readable and the write was rejected. Original DB hash unchanged. The first candidate replay held an uncommitted write transaction and timed out; the corrected harness commits the deliberate mutation before exercising the independent readers.

## Verification

Parent: 15/15 new cases failed. Candidate: 273 tests passed in 17.65 s; 23.14 s wall, 169516 KiB peak test-process RSS, not full application resource qualification. Fifteen new controls use actual SQLite across UTF-8/UTF-16le/UTF-16be with invalid TEXT, BLOB, negative, fractional and nonnumeric order values. Healthy peer, archive record, read snapshot, row preservation and write denial checked.

Command:
```sh
PYTHONPATH=. python -m pytest -q --tb=short tests/test_batch_position_damage.py tests/test_batch_create_admission.py tests/test_batch_claim_options.py tests/test_batch_ack_identity.py tests/test_batch_item_metadata_damage.py tests/test_batch_timestamp_recovery.py tests/test_batch_write_admission.py tests/test_batch_status_storage.py
```

Tested production blob d320af0a78b699ff265451b6edcf8a566da7d273; new test ead67e6be6bdae001ddea5945be8df63c97c6f8d.
Parent log SHA256 e242d451aebbbb98cdbc8b0f2a914e96842f766b2b6cb8269182382b91304b1e; candidate log SHA256 c18bc364b8bde603f62047464d1d815f7ecab0c0d778dbc0549b944e630f55b8.

The original actual live report failed overall: two YouTube sign-in failures and one Vimeo sign-in failure; Dailymotion and mixed-batch restart passed, but the unchanged late-dialogue checker failed the world_changed timing anchor (crossing the allowed boundary). Do not regrade or bypass. This run does not execute new inference. Job 159155250522 log endpoint again returned HTTP404 BlobNotFound at 12:13 UTC. Direct Git DNS unavailable; local faster-whisper, PyAV, CTranslate2 and yt-dlp absent, pip download returned no matching distribution. No provider, ASR accuracy, browser, packaged install or resource gate closure. No version or gate change.
