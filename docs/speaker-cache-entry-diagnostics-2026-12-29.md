# Speaker cache entry diagnostics — 2026-12-29

Parent cumulative checkpoint: ba187a24374fd9caac973c5cdf2a43e404aa8e4a; draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read release gates and continuation comment 8178066270 before selection.

## Defect and change

A required empty model checkpoint was reported as present; directories, dangling links and special files were reported as ordinary first-use downloads. A missing early file short-circuited inspection of later damaged entries. These are misleading setup diagnostics for the optional public CPU speaker workflow.

Check all five existing required entries using metadata only. Missing files still allow first-use setup; nonempty regular files and valid links to them retain the prior presence semantics. Existing zero-byte, nonregular and dangling entries instead produce an explicit sanitized cache error and do not claim speaker configuration readiness. Do not read, hash, download, change or remove weights; do not claim inference verification. No change to model selection, diarization, actual inference or provider policy.

## Verification

Recovered the complete production diagnostics.py locally; Git blob bd4b7d8402ba71492dd1938bce4f56585600dcc1 exactly matches the parent. Candidate blob a0f7e472371b4bd8d1b4b5cf83cfe8c7ddc9afb8; maintained regression test blob 0aa0cee2441b6a4b3d7fb96025e3a8602947c189.

Actual Python 3.13 pytest with complete production report() and real temporary filesystem, controlled model/package/settings boundaries (external enhancements/runtime helpers replaced with stubs; no network or model inference): parent 4 passed, 17 failed (0.29 s); candidate 21 passed (0.14 s). Five filenames x three malformed shapes, missing-first/damaged-later, real POSIX FIFO, missing/partial/complete/valid-symlink controls. Assert cache/config flags, warnings, no path/token disclosure, unrelated service availability and unchanged filesystem. Fixture nonempty data is not model weights, and this is structural presence only, not checksum validation or proof of inference.

Direct clone failed DNS. Exact feature PR workflow 51499775348 Ubuntu job 159155279324 returned HTTP404 BlobNotFound on this run; job metadata had no steps. No duplicate hosted run. Full application/native speaker, current browser and platform qualification remain unverified. Keep cumulative checkpoint separate from unqualified draft feature. Version remains 0.3.0; no gates weakened or closed.
