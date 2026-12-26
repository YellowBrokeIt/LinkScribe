# Reject conflicting launcher health framing (26 December 2026)

Draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7; verified cumulative parent 36d25d9336d164ac454a2bf8de3f108fc73d32ef, 57 ahead / zero behind. Read V1-RELEASE-GATES and latest PR continuation #8090822673 before choosing work. Exact parent desktop_launcher.py recovered from GitHub and checked locally with git hash-object: 9bebfe402c4530f2ff298ea1541e4d240c63dc09.

## Reproduced defect

The launcher requires a fixed Content-Length health response, but Python http.client reads chunked data when Transfer-Encoding is also present. The old probe accepted a valid-looking JSON body in an unterminated chunked response and accepted both identity and unknown transfer encodings alongside Content-Length. These are constructed real loopback socket regressions, not observed production incidents. The candidate rejects Transfer-Encoding before reading any body; normal fixed-length health, installation identity, duplicate-length rejection, body-size checks and deadlines remain unchanged.

## Verification

PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/test_launcher_health_framing.py

Parent: four failed, four passed (0.08 seconds). Candidate: eight passed (0.04 seconds). Actual TCP requests and raw HTTP replies; no mocked parser. In a separate real subprocess check, a temporary minimal FastAPI app returned a JSON health dict with the correct installation identity. Two cycles using ensure_server, probe, ensure_server again (reused the same PID), _stop_owned_child, and a refused-connection probe passed. This is a real uvicorn startup/reuse/shutdown check, not a full LinkScribe installation/restart or browser test. No native Windows/macOS check or full regression suite claimed.

Locally tested source blob 25fc7ad03ae9c41dcc56e7b6a8bbf2a91dd53ac5; test blob f4f0a417269a6d28997ee375657e99f6a13dda19.

## Remaining release blockers

Fresh hosted log retrieval for jobs 160112353523 and 159155250522 at 11:15 UTC failed with HTTP 404 BlobNotFound. Direct Git DNS resolution also failed; faster_whisper, av, and ctranslate2 were absent locally. No redundant expensive hosted rerun, provider workaround, fresh inference, full cumulative qualification, or gate closure. Version remains 0.3.0. Isolated review branch used to preserve ongoing draft feature work.
