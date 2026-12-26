# Preserve directed weekday ranges with alternative English connectors — 26 December 2026

Exact cumulative parent 92b85c997ad15b24dcd95a6107ec68ffb5699a12, 58 ahead and zero behind draft feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read release gates and newest PR continuation comment 8091680679. The source module was recovered from GitHub and its local Git blob hash matched 6453e38fac820416097cc7d25086ddb2dc6748a6.

## Reproduced defect and correction

A constructed English/Greek range test demonstrates that reversing Monday and Tuesday could pass validation when the English side uses "through", "until", or "till" rather than "to". Recognize those explicit connectors only within the existing complete single directed range. Unordered between/and, multiple mentions, possessives, qualified endpoints, repeated/plural names and ambiguous Greek personal names retain existing behavior. No claim about inclusion/exclusion of the endpoint, general semantic fidelity, or fresh model output.

## Verification

Run PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_weekday_connector_range.py. Parent 7 failed / 13 passed; candidate 20/20 passed. Combined with exact parent tests/test_weekday_directed_range.py, tests/test_weekday_between_range.py and tests/test_weekday_range_end.py (all three local blob hashes matched GitHub): 73 passed in 0.18 seconds. The latter includes two retained known wrong-day cases. Candidate source blob 7d8ba902bdd43ddf3d3e8f9d310319f552dbc429; new test blob 1f00b3ceee21bb83b8221cdd45fedd8d0dc263b2. This is a deterministic validation test, not new bilingual model inference.

## Full qualification still blocked

Fresh hosted log retrieval for jobs 160112353523 and 159155250522 returned HTTP 404 BlobNotFound. Exact draft feature head's four push workflows and one PR workflow show completed/failure; the unit platform job summaries have no steps and no artifacts. Cumulative qualification run 51791080374 also shows failure. Direct Git DNS resolution failed in this environment. Native faster-whisper, PyAV, CTranslate2 and yt-dlp were absent; local ffmpeg and espeak are available but do not substitute for supported recognition. No redundant costly hosted rerun, no provider workaround, no fresh inference or release gate closure. Version remains 0.3.0. Preserve active feature branch by publishing the cumulative checkpoint to an isolated branch.
