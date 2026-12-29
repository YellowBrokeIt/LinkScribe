# Speech-cache readiness must match the resolved alias — 2026-12-29

Parent cumulative checkpoint: bb1792be99f39ed2288f4d681cc6e69b88cfdd34. Draft PR #2 feature head: c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Version remains 0.3.0. Release gates and latest PR continuation record reviewed.

## Defect and correction

Preparation previously admitted required nonempty files without checking their repository identity or exact main reference. A controlled external reference removal, change to a nonexistent revision, or whitespace corruption after actual local Hub resolution caused a false success, followed by a real LocalEntryNotFoundError on the next offline resolution. Portable verification also checked main before potentially lengthy file hashing, not afterward.

Preparation now validates the canonical Hub layout, exact main ref and requested repository after checking required files. Portable verification repeats the reference and path-link check after hashing. Existing model selection, download policy, offline constraints, vocabulary requirements, checksums and source preservation remain unchanged. No writes or attempted repairs of the selected cache. These are point-in-time checks, not a filesystem transaction or a guarantee against changes after return; nonempty files still do not prove native model usability.

## Local verification

Exact parent source blob b9aec7f4d43f0c1dd221d49f26448a79ab5a1cf1; original setup test blob ab923e23c4f2ff79835f358f0238a761944c340e; both recovered local bytes matched Git identities before modification.

Candidate source: 5976e3107f0411ecad8e3ddab5972b70303dfd3d.
Candidate existing test: 7e5a81030c4d0a7e163aeaa73ee871f1c1ae9d26.
New test: 2d8d0ad904cf7c34a07a52efba06f419f475f3e0.

- Exact parent: 4 passed, 11 failed in the new regression.
- Candidate: all 15 new controls passed within combined 72/72 in 0.75 s. Existing fixture now models genuine Hub directory/ref layout and repeats prior positive, missing-file and offline-setting assertions for all four aliases instead of a generic directory.
- Actual installed huggingface_hub 1.16.1 snapshot_download(local_files_only=True), real local filesystem, copied-cache hashing and resolver checks. Faster-Whisper download_model boundary simulated to control the race; synthetic file payloads, not native weights. No external model access.

Command: PYTHONPATH=. pytest -q tests/test_speech_cache_resolved_identity.py tests/test_prepare_speech.py

## Remaining limitations

Git clone DNS resolution unavailable, faster_whisper/ctranslate2/PyAV absent; exact cumulative job 160112353523 log retry returned HTTP 404 BlobNotFound on this run. No redundant hosted execution. Other existing suites, full package/actual model loading, native bilingual quality, provider, browser and whole-machine resource qualification remain unverified here. No acceptance gate weakened or closed.
