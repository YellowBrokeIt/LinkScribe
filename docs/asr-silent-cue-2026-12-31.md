# Do not count silence-only cues as sound coverage — 31 December 2026

Exact cumulative parent 1d4d03179dbba1f3e3c40c38b85278fac50da1ad, 196 ahead and zero behind draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES and the latest isolated-sound evidence. Local reconstruction matched production Git blob 1a56747a44c1e5014a5a3cb88a6a639503fad1fa and prior isolated-sound test blob e0b880093993e87a08db2ffe6cd9b416e938caf8.

A short internal digital pause (500 ms, below the 600 ms split threshold) can contain a native cue that overlaps none of the surrounding sound. Previously, a 400 ms cue entirely inside that pause exhausted the 250 ms coverage tolerance and suppressed the advisory. The correction excludes only cue-union intersections consisting entirely of digital zero. Any intersection containing even a nonzero sample still counts in full, retaining the existing conservative tolerance, duration and grouping rules. No recognized text, audio, inference settings or release criteria are changed.

New focused tests: parent 6/13, candidate 13/13. Combined candidate with exact prior isolated-sound tests: 29 passed in 0.14 seconds, 131988 KiB peak test-process RSS. Candidate module blob 0f7e9c66d14bd65e163add60947051bc1c73749a; new test blob 428f2303e976a649c29b0c8d10a73b7fb5b24cfc. Constructed PCM and English/Greek cue strings only, including a scan-block boundary and positive coverage controls. Not actual recognition, language evaluation, full app testing or whole-machine resource qualification.

Fresh direct git access failed DNS; package discovery lacks PyAV, Faster Whisper, CTranslate2, yt-dlp and Ollama. pip download of faster-whisper 1.2.1 returned no matching distribution. Upstream installation route reviewed (https://pypi.org/project/faster-whisper/). Qualification run 51791080374 has no artifacts and its failed job 160112353523 log returned HTTP 404 BlobNotFound on this run. No redundant hosted execution initiated.

Separate review checkpoint; no existing refs overwritten, no merge or release, version remains 0.3.0. All open gates remain open.
