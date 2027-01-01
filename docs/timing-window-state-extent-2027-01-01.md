# Intermediate fixed-text timing window extent — 2027-01-01

## Basis
Read the unchanged acceptance gates and the preceding speaker-fingerprint evidence. Exact cumulative parent a37bdf06c4a6cb34f2938abdfef48154dda3d064, 213 commits ahead and zero behind draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Enumerated all current branches (five pages). Archive 149986a supplies the exact parent asr_timing.py (blob cb6674df1bb33048dc0b7736a50140442937a418); all three older tested modules match the cumulative parent.

## Failure and correction
The fixed-text postpass formerly validated an intermediate get_end timestamp against the entire recording, not its own encoder window. Six constructed English/Greek three-window regressions demonstrate globally valid but window-invalid values (1.2 seconds from the 0–1 window, 0.9 or 2.2 from the 1–2 window) reaching subsequent duration-adjustment calls before local projection rejected the originating interval. The final-window overrun already had a local fallback.

Compute the existing projection window boundaries once and also validate intermediate state against them (same 1 ns tolerance, retaining the original finite/global physical check). A malformed state cannot influence the next encoder window. Existing fail-closed optional-timing exception policy retained; final-window fallback and ordinary valid state remain unchanged. No recognition repetition, change to source words, token mapping, model, provider rules, or acceptance gates. This is a conservative rejection of uncertain optional timing, not a new inference or a measured accuracy improvement.

## Local verification
Linux/Python 3.13.5, real NumPy waveform arrays with constructed native interfaces; no pretrained model run. Exact parent 4/10 passed; candidate 10/10 passed. Combined suite 60 passed in 1.15 seconds, wall 5.00 s, peak test-process RSS 136288 KiB (133.1 MiB).
Command: python -m pytest -q tests/test_timing_window_state_extent.py tests/test_timing_word_container_admission.py tests/test_timing_word_record_shape.py tests/test_timing_conflict_frontier.py --tb=short
Candidate source blob 634b875d315a71b2478ea25098a729362c8ef170; new test 9a682287e597aec25c6ebdf1d409ddeae3bbd96f. Existing exact-parent test blobs:
- test_timing_word_container_admission.py cbde78859091d82deb9b526d7fd6d887d42bec2f
- test_timing_word_record_shape.py 0630a7d55e243f9fce2c1ccf2f0ff639cb16731c
- test_timing_conflict_frontier.py 80fcc7e4c722c1d4a2cf51c3d977f4b5634077c3
The combined run includes a retained native-output projection replay, checked against the previously frozen SHA-256 abf6ad93ec75a2a3c95138e3e8c2d9181e2daf52b01edc7a9c8eb5b57a384f17. It does not establish new acoustic alignment.

## Remaining qualification
Git HTTPS still fails DNS resolution. Explicit official PyPI download with no retries returned no matching distribution for faster-whisper==1.2.1; faster_whisper, av, onnxruntime, ctranslate2 and tokenizers are absent. Actual hosted log retrieval for job 159155250522 again returned HTTP404 BlobNotFound on this run. No redundant costly hosted run dispatched. Entire current application, native inference, provider availability, native Windows/macOS, bilingual meaning, and release resource/installation qualification remain open. No v1.0 gate closed or weakened. Version stays 0.3.0.
