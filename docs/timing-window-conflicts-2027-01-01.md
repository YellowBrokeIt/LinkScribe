# Intermediate encoder-window conflict admission — 2027-01-01

## Basis
Read the exact acceptance-gate table and previous timing-state evidence. Verified cumulative parent c4e10cb1be0fa10370b13e8348028e250d71d7ac, 215 ahead and zero behind draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7; enumerated January 1 review branches. Recovered user archive 149986a and reconstructed exact parent asr_timing.py blob 7109432a348d07b7dd01f90e8db30212754f1017. No prior branch modified.

## Defect and correction
The preceding local admission checked only the segment owning get_end, so the owner could be individually valid but conflict with an earlier adjusted interval or a neighbor restored to its baseline. Final projection then rejected the very word used to seed a later window. Four new English/Greek regression cases reproduced this. Project all segments in the current window through the existing conflict frontier before accepting the owning word. Preserve final-window localized fallback and permit an earlier invalid but nonconflicting segment to fall back independently. This remains deliberately conservative when the state owner is rejected. Cross-window conflicts arising from later windows are not independently prevented by this correction.

## Verification
Linux Python 3.13.5, NumPy 2.3.5, pytest 9.0.2. Parent 6/10, candidate 10/10; combined 60/60 in 1.47 seconds, elapsed 5.62 seconds, peak test-process RSS 136100 KiB (132.9 MiB).
Command: python -m pytest -q tests/test_timing_window_conflicts.py tests/test_timing_word_container_admission.py tests/test_timing_word_record_shape.py tests/test_timing_conflict_frontier.py --tb=short
Candidate source blob 3f6d6752991c961005389a38129d81c1836455f6; regression blob 7898d6eb04388784756a1977358fa316a760b29b. Recovered three supporting test files matched previous evidence hashes cbde78859091d82deb9b526d7fd6d887d42bec2f, 0630a7d55e243f9fce2c1ccf2f0ff639cb16731c and 80fcc7e4c722c1d4a2cf51c3d977f4b5634077c3. Constructed native interface controls, not fresh pretrained speech inference; the previous timing-state regression file was not part of this test run.

## Qualification blockers
Git HTTPS still fails DNS resolution. Official PyPI download with no retries returned no matching distribution for faster-whisper==1.2.1, although public PyPI confirms the wheel exists. Native packages faster_whisper, av, ctranslate2, onnxruntime, tokenizers absent. Current requirements already constrain av below 17, so no change made for the upstream PyAV 19 incompatibility. Actual hosted log retrieval for job 159155250522 returned 404 BlobNotFound; the feature head's four push workflows failed and its candidate artifact listing is empty. No redundant hosted execution dispatched. Full current application, native inference, bilingual meaning, provider access, native Windows/macOS, resource and installation qualification remain open. Version stays 0.3.0; no acceptance gate changed or closed.
