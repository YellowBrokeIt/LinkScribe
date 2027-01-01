# Stable speaker-cache fingerprints — 2027-01-01

## Basis
- Verified cumulative review head d995e26ab18e8f531a421e42458d3e0d577600b4, 212 ahead and zero behind draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read the release gates and preceding core speech dependency discovery evidence. Enumerated dated review branches and rechecked both heads before publishing. No reset or rewrite.
- Recovered diarization.py from retained source archive 149986a; Git blob 9a6c862c904bf56688a13776c953524735ab530a exactly matches the current cumulative parent. All seven existing test files in the selected regression were separately fingerprinted against that parent.
- Reproduced a model provenance defect with actual file operations during hashing. The old function could return a hash of an unlinked, modified, truncated or growing checkpoint, or silently report a partial inventory after addition/removal. A file already hashed could change while a subsequent file was read. Each of seven controls failed on the exact parent (2 stable-cache controls passed).

## Correction
Snapshot the set of regular checkpoint/YAML files and their device, inode, length, modification and change time. Verify each opened descriptor against its admitted identity; hash exactly the admitted bytes with reads of at most 1 MiB, check for growth or truncation, and verify descriptor identity again. Recheck the whole cache inventory after the final file. Return the existing readable optional-feature error on a detected change instead of reporting an inconsistent digest. Ordinary stable files, empty files, valid symlinks to regular files, absent cache directories and unrelated files retain existing behavior. No file is modified by verification. No change to model choice, clustering, diarization thresholds, provider access, or acceptance gates.

This detects ordinary concurrent changes during the fingerprint scan; it is not an adversarial filesystem security guarantee, a model authenticity check, or a binding of a previously cached in-memory encoder to weights on disk at inference time. The latter remains separate work.

## Verified locally
Linux/Python 3.13.5. New real filesystem controls: **2/9 before, 9/9 after**. Combined **83 passed in 3.37 seconds**; elapsed wall time 9.26 s, peak test-process RSS 309880 KiB (302.6 MiB). Includes existing real Torch CPU tensor/thread-budget controls, numerical clustering, geometry, sample clocks and bounded windows; no pretrained model inference. Selected exact-source suite:
`python -m pytest -q tests/test_speaker_fingerprint_consistency.py tests/test_speaker_evidence_bounds.py tests/test_speaker_cluster_admission.py tests/test_speaker_turn_coverage.py tests/test_speaker_decoder_clock.py tests/test_speaker_constructor_threads.py tests/test_speaker_sample_boundaries.py tests/test_speaker_window_budget.py --tb=short`

Candidate production blob ca6c3b6fbb9a49fb9cb86c205a02822304311abf; new test 4214b73ec41d89509a9647f7c13cf37d1760fc0d. The existing bounded reader test wrapper now forwards its real descriptor (new blob 91c6eeef3b44bb104158cb329a9c84a95709521f); original read bounds and assertions are unchanged. Other six tested files exactly match the parent:
- test_speaker_cluster_admission.py e10cac63a4ac37555c59f8f77459dd307926cccc
- test_speaker_turn_coverage.py 4de635110638d43eda09c7a91375892714d7e
- test_speaker_decoder_clock.py 6a87bcdafbb6811134f8b188ed67ab4d14f70680
- test_speaker_constructor_threads.py 7de93be5f4100c5c42baaf57991a0938f0dd086f
- test_speaker_sample_boundaries.py a530a47916cb32b255e1056ccd998330790af878
- test_speaker_window_budget.py 75d35bcb78040c14c8f709eded387d7df2

## Remaining qualification
Git HTTPS checkout failed DNS resolution. Fresh explicit pip download of faster-whisper==1.2.1 reported no matching distribution, although the official release exists at https://pypi.org/project/faster-whisper/1.2.1/. Local faster_whisper, av, onnxruntime, ctranslate2 and tokenizers are absent; Torch and SciPy are present. Hosted job 159155250522 log retrieval again returned HTTP404 BlobNotFound on this run. No redundant hosted execution dispatched. Native inference, current whole-app integration, native Windows/macOS, language semantic quality, live providers, and full resource/installation qualification remain open. No v1.0 gate weakened or closed; version stays 0.3.0.
