# Batch subtitle-warning JSON escape coverage — 2026-12-29

Parent e417474b8245893283840e07bae2d9ad35b8e7b6; draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read the release gates and preceding SRT evidence.

## Reproduced defect and correction
The batch history warning reader prefiltered stored SQLite TEXT for a literal arrow. Valid JSON can spell each ASCII arrow character as a Unicode escape, with either hexadecimal case. The admitted decoded transcript and translation then triggered the SRT warning, but batch history omitted it. No media or subtitle policy is changed. Add two parameterized, case-exact SQLite GLOB patterns to the existing conservative prefilter; the existing decoded admission and warning logic still decides whether any diagnostic is warranted. Literal escape spelling is not itself a warning. Ordinary rows are not decoded. No source, translation, stored warnings or revision is rewritten.

## Verification
- Recovered historical source ZIP artifact 17728649153; inner ZIP SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc. Reconstructed exact current warning-reader and warning helper functions and verified all twelve relevant library function slices against parent source (FNV-1a64). Parent reader b7676ccb6d9c8138; candidate b55831bb3c46d822. Other modules and historical tests are not full-current-head qualification.
- Real SQLite regression: all 27 literal/lower/upper escape combinations across source/translation/both, immutable raw records, false positives, ordinary rows not decoded, NUL/BLOB compatibility, and 501-row boundary. Parent 11 passed, 79 failed; candidate 90 passed (4.29 s). Combined warning and metadata tests 116 passed (14.76 s). Regression file Git blob 7bd16d2f65748de41bd1a8b555a390981df40415.
- Isolated SQLite prefilter benchmark on 22,503,900 bytes in 300 ordinary bilingual rows: best of three parent 40.0 ms, candidate GLOB 60.7 ms, alternative four extra instr scans 121.9 ms. All found zero candidates. This is not application resource qualification.
- Direct Git clone remains DNS-blocked; retrieved prior exact-feature job 159155279324 log again and got HTTP 404 BlobNotFound. Native ASR dependencies absent locally. No redundant hosted execution, fresh native inference, full browser/network/package qualification or v1.0 gate closure. Version remains 0.3.0. Preserve unmodified draft head pending integration qualification.

Next: recover exact full executable tree and run genuine full application qualification. Also investigate literal SRT markup interpretation separately: local FFmpeg reproduction showed loss of arbitrary angle-bracket tags and ASS override sequences; no correction for those patterns is claimed in this checkpoint.
