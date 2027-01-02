# Punctuated non-speech cues — 2027-01-02

Parent 659c8a17c78b060bbb6ebc8ba42ce9948a09f365, cumulative review branch. Read V1-RELEASE-GATES.md and the preceding cumulative editor record. Restored source_highlights.py from the user-supplied 149986a archive plus exact comparison patch; verified parent blob 10faa1ecf31204c01f67bff6c9a5c7733f3fa105.

Reproduction: punctuated known caption cues such as [Music]. were treated as spoken excerpts. A punctuation-separated music/applause bridge also severed a dependent correction or count from its preceding claim. New constructed English/Greek regression tests: 7 passed, 8 failed before correction. Candidate consumes only explicit sentence punctuation, whitespace and dashes following recognized markers, preserving unknown bracketed content, words, numbers, original source, and legacy saved excerpt compatibility. No change to excerpt limits or source fingerprint.

Local test command:
```
PYTHONPATH=. /usr/bin/time -v python -m pytest -q tests/test_highlight_punctuated_markers.py tests/test_highlight_nonspeech_markers.py tests/test_highlight_marker_context.py tests/test_source_highlights.py tests/test_highlight_inline_marker_context.py tests/test_highlight_explicit_correction.py --disable-warnings
```
89 passed, 24 subtests passed (8.47s pytest, 14.13s wall, 158360 KiB peak RSS). The five pre-existing test-file blob IDs were compared with the parent. Production selector blob 81566d47c3169377b51d4469bb9305e6c88e7651; new test blob fa48a8aef3c79e7b5195798531508297f4df3904. Backup-related test in this selected suite used archive-era library/backup dependencies, not exact-current dependencies.

Both existing frozen corpus splits were rerun with tests/evaluate_source_highlights.py --fail-on-review-flags: six development cases, 25/25 reference coverage goals; four validation cases, 18/18 goals; zero execution failures or review flags in either split. Source SHA256 ec062874240a4e94ece4cdddd2e646b3f53291897f48bb55cafbad8b92fd2cd7; development corpus SHA256 7894fe03fc8b5c966932cbfca15cbe8724866d5f8072555a7ed82aaceb29fc83; validation corpus SHA256 13ada67c8b06383f995db4c2183b05a1ab8be67dd83ee645ec708cffb4641a49. These previously used corpora are regression evidence, not new independent semantic approval. No native model inference, full app or current-head backup verification.

Feature/PR head c7d4f84478a0a70a7ed22924048cf0a30544b9f7 remained draft. Latest pull_request workflow 51499775348 failed on three platforms; Ubuntu job 159155279324 log retrieval returned HTTP 404 BlobNotFound and step summaries were empty. Direct GitHub clone failed DNS resolution; faster_whisper, av, yt_dlp absent locally. No unsupported provider or model access attempts; no new hosted run dispatched for this selector-only fix. Preserve draft PR and release gates; version remains 0.3.0.
