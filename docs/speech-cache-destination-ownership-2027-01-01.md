# Portable speech-cache destination ownership — 2027-01-01

## Basis
- Cumulative review parent: 5ba32a07451259d15f9a0eb01c49872f813b6733 (review/single-input-drop-admission-2027-01-01).
- Draft PR #2 feature head: c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Parent was 210 commits ahead and zero behind; the draft feature branch is not rewritten or merged here.
- Read docs/V1-RELEASE-GATES.md (blob 939a41ba141f53b354abf9daa5e8012d5be1564b), including the acceptance/evidence rules, and the previous single-input-drop continuation record.
- Recovered source from the retained archive links-source-149986a(1).zip. The relevant parent production file matched GitHub blob b7669c4cad0ca2f0bedb65c752ee7182174b14b2, and all ten existing test files selected below matched the cumulative parent's Git blob IDs. No unverified reconstruction is counted.

## Reproduced defect and correction
A portable model-cache copy reserves a new destination directory before potentially lengthy source hashing, copying and verification. If the destination is renamed and replaced in that interval, the previous implementation can populate an unrelated directory, even return success, or recursively delete unrelated files while cleaning up the failed copy. This was reproduced using actual filesystem operations and injected deterministic timing at the hash/copy boundaries, not mocked filesystem state. A directory symlink replacement could receive copied files before verification rejected it.

The copy now records the reserved directory's device/inode identity, rejects a non-directory or reparse-point replacement, and rechecks ownership at mutation boundaries and after verification. Cleanup checks ownership before recursive removal; if ownership changed, it preserves the moved partial cache and the replacement, retains the original exception, and attaches a cleanup note. Cleanup errors no longer hide the initiating error. Ordinary owned-cache failure still cleans up, and normal cache transfer/checksum validation is unchanged.

Scope: this detects ordinary observed path replacement during long operations. It is not a claim of race-proof protection against an adversary changing directories between individual filesystem calls, against arbitrary concurrent edits inside an unchanged directory, or native Windows junction qualification.

## Verification
Linux, Python 3.13.5, actual temporary directories and miniature synthetic cache files; no model download or inference required for this filesystem risk.
- New regression file against exact parent: 4 passed, 5 failed (the failures include success after replacement, unrelated directory deletion, and writes through a replacement symlink).
- Candidate: all 9 new cases pass; real directory and symlink replacements during source hashing, copying and output verification; failure after replacement preserves unrelated data and the initiating exception; normal copy and owned failure cleanup pass.
- Combined selected test suite: **152 passed in 7.90 s**, wall time 10.96 s, peak test-process RSS 175524 KiB (171.4 MiB), no skips. This is not a whole-machine or speech-model resource measurement.
- Command: `python -m pytest -q tests/test_prepare_speech*.py tests/test_speech_cache*.py --tb=short`.
- Exact candidate production blob: 02fdcbf79b016159c5bde89d20fcec251abd81b3.
- Exact new test blob: 099e0572428a5a3ea796dc51b2cbf9e2354d9889.
- Existing selected tests matched parent blobs: test_speech_cache_copy_integrity.py 9409dbc4ea392a5becc24a6a6287819a9c97779c; test_prepare_speech.py 7e5a81030c4d0a7e163aeaa73ee871f1c1ae9d26; test_speech_cache_stable_inventory.py b30de985d358aeb1b0718d721c5fc8de778c040e; test_prepare_speech_completeness.py 88ebb6d6e8974d8667d9c3bee9e4c33337cc7550; test_prepare_speech_source_snapshot.py b717b6c76ca5e41266bdbe7d70b2d685463e441b; test_speech_cache_main_ref.py 55174fcf169c230cc7e94851fb7b61bc8e2cbe72; test_speech_cache_manifest_admission.py 4799718a5ef0b68eec266d3c5d1a37ad67d3ed90; test_speech_cache_resolved_identity.py 2d8d0ad904cf7c34a07a52efba06f419f475f3e0; test_speech_cache_transition.py 02aa7025a9039acd3428368ddb04b2bb56e7191f; test_speech_cache_vocabulary_names.py 6859aee532fac2936147f0f574e38fb5d8369701.

## Native qualification blockers and next steps
GitHub job 159155250522 log retrieval was retried and returned HTTP 404 BlobNotFound at 09:27 UTC; feature workflows 51499775348, 51499765913, 51499765877, 51499765900 and 51499765927 report completed/failure. Explicit PyPI package retrieval (`python -m pip download --no-deps --disable-pip-version-check --retries 0 --timeout 5 --index-url https://pypi.org/simple faster-whisper==1.2.1`) returned no matching distribution in this environment despite the public PyPI release listing. No fresh native speech, translation, model installation or whole-machine resource qualification is claimed. No hosted rerun was dispatched for this locally reproducible filesystem defect. Continue native dependency/access recovery and integrated qualification; keep all existing acceptance gates intact. Version remains 0.3.0.
