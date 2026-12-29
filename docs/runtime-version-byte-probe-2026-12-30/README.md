# Runtime version probe — 30 December 2026

Parent: 18e3466325f983fa865fe650bf7e851914e73653; draft PR #2 feature head observed c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Recovered exact runtime_check.py and both existing runtime binding tests from the GitHub connector, confirmed local Git blob IDs. No archive from previous runs was available in this local container.

Actual POSIX child processes reproduced a false unsupported-runtime result when otherwise valid ASCII version output was accompanied by non-UTF-8 stderr or a later stdout line. The old Unicode regex also accepted fullwidth digits. The probe now discards irrelevant stderr and parses ASCII version bytes from the first stdout line. Nonzero exit status, prereleases, below-minimum and unknown Node release lines, path binding and four-second timeout are unchanged. No provider policy or minimum runtime versions changed.

Local Python 3.13.5, pytest:
- Parent new regression suite: 5 failed, 11 passed (0.27 s).
- Candidate: 16 passed (0.20 s).
- Candidate plus exact retained executable/symlink binding tests: 30 passed (0.38 s).
- Parent source 343b038bbfcce1cd5196cf967f83d6af5895af8e.
- Candidate source bbd4c11f4c8602fda9151b04c9c9b8e32048a604.
- New test 97ed313c7bf467a94601842526f2e38cb23a309f.
- Existing tests 7d8037468754a3147347b3b9547bcc2f62fda242 and 030efdeaf661797588340276c714347b47fbf730.

Fixtures are real child processes with controlled output, not installed Node/Deno inference or provider acquisition. Direct Git clone again failed DNS. Exact feature workflow 51499775348 failed all three platform jobs; Ubuntu job 159155279324 log retrieval returned HTTP404 BlobNotFound, so failure cause cannot be established. yt-dlp, faster_whisper, PyAV and CTranslate2 were unavailable locally. No hosted rerun, no full current-runtime replay, no whole application resource measurement or new release-gate closure. Version remains 0.3.0. Continue from this review checkpoint, not a historical recovery baseline; prioritize integrated application execution. 
