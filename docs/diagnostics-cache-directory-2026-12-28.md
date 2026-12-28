# Cache directory setup diagnostics — 2026-12-28

Parent cumulative checkpoint: b94c181e1d2c63e2bd1660e26c4a29da494a080d; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Version remains 0.3.0.

## Defect and fix

The exact parent diagnostics report a normal first-use download (and configured speakers) when either local model cache points to a regular file, a descendant of a file, a dangling directory symlink, or a descendant of that symlink. Actual temporary filesystem tests reproduced all eight cases. Inspect the nearest existing ancestor using stat and lstat without creating, deleting or writing anything. Distinguish invalid cache paths from ordinary missing directories; preserve dependency and inference status, valid existing directories and valid directory symlinks. Emit existing setting-specific sanitized error messages rather than private paths. The structural check is not a guarantee of future write permissions or model integrity.

## Verification

Recovered Dec 24 source archive from artifact 17728649153; nested SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc (source 4fd493d84dce8eeb241f908f851e5e0c1633604e). Reconstructed exact current diagnostics.py (9ab28640f6089e8d1d7886da06d678cc9367c4d3); surrounding app historical, current speaker_cache_dir/speaker_backend and Marian cache_root/cache_status source match historical implementations used in this test. Test files test_enhancement_robustness.py (153c087975ba7ea0d27f104f1493b7801752254e) and test_speaker_integration.py (65bf5b5dc14684f296e01b35693a1c77cf39c6be) match current published blobs.

New regression: parent 3/11 passed (eight missing error fields), candidate 11/11. Selected diagnostic/cache tests: 26 passed, 34 deselected. Complete three-file suite: python -m pytest -q tests/test_diagnostics_cache_directory.py tests/test_enhancement_robustness.py tests/test_speaker_integration.py --tb=short; 60 passed in 2.65s. Model availability and loopback model inventory are controlled; filesystem operations are real. Tested changed blobs: diagnostics.py bd4b7d8402ba71492dd1938bce4f56585600dcc1; tests/test_diagnostics_cache_directory.py 5900bf7483efb8ec4f99f0c9a7fe813ab8b86fc0.

## Limitations and next work

Exact draft-head workflow 51499775348 failed on Linux/macOS/Windows with null job steps; renewed request for job 159211952554 log returned HTTP404 BlobNotFound. Newest available source artifact still Dec 24; local Git DNS failed. No fresh native speech, provider, generated-text, browser or full bundle qualification; no gates weakened or closed. Continue native qualification and cumulative source integration.
