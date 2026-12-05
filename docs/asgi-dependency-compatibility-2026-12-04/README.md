# ASGI dependency compatibility recovery — 2026-12-04

Parent: 087b22cd298bec825e279406eb4c91420eade8c9, draft PR #2. The exact-head platform push and PR, independent QA, browser QA and archive-install workflows failed. The independent language and speech jobs were skipped because the API matrix failed; there is no new inference result to evaluate.

## Actual failure and dependency comparison

- Independent QA [47386848382](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47386848382), Python 3.11 job 145229336427 and Python 3.13 job 145229336474: each 218 failed, 1845 passed, 3 skipped, 10 errors, 54 subtests passed. The recurring exception is `TypeError: get_logger() takes 1 positional argument but 3 positional arguments (and 1 keyword-only argument) were given`.
- Fresh launcher job 145229335972: repeated real HTTP 500 responses on /health. Traceback runs through uvicorn, FastAPI applications.py:1229, and fastapi/telemetry/_asgi.py:332, at `logger=_logs.get_logger(`. This is before application route handling.
- Platform PR [47386860245](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47386860245), Ubuntu job 145229376595: same exception and same failure counts. All three OS jobs failed.
- Browser [47386848447](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47386848447) failed; its installation log contains FastAPI 0.165.1, OpenTelemetry API 1.46.0 and Starlette 1.10.0. Candidate [47386848488](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47386848488) archive creation passed but actual installer timed out, job 145229509949. These startup failures are consistent with the API failure; their individual launcher logs were not recovered in this increment.

The preceding exact-head independent Python 3.11 job 145185942347 ([47374514407](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47374514407)) successfully installed FastAPI 0.165.1, Starlette 1.10.0, Uvicorn 0.55.0 and OpenTelemetry API **1.45.3** at 16:19:33 UTC. The failing Python 3.11 job installed the same three framework versions but OpenTelemetry API **1.46.0** at 17:26:01 UTC (CTranslate2 also moved from 4.9.1 to 4.9.2, but the stack fails in telemetry before recognition). The fresh installer log likewise records FastAPI 0.165.1 requiring OpenTelemetry API >=1.44.0, and resolving 1.46.0. The evidence supports a newly incompatible transitive dependency, not a proven language-prompt defect or application routing bug.

## Candidate

Add an explicit temporary opentelemetry-api==1.45.3 constraint to the ordinary requirements manifest, restoring the known passing telemetry API version in both fresh and existing environments that install requirements. Leave the existing FastAPI range and all other dependencies, application code, models, provider restrictions and release thresholds unchanged. Do not patch or disable third-party telemetry. The narrow pin should be revisited when a compatible upstream pair has passed actual fresh-install and request tests. It does not lock the entire environment or establish future compatibility or security status.

Add two maintained tests: parse the actual requirements and verify the known passing version is admitted and the known incompatible version is excluded, and issue a real HTTP request through an otherwise empty FastAPI application using TestClient (no telemetry mock).

## Local verification and limitations

Local parent requirements blob 1a781ab91878feb3b1209a298562bdf69e96689f matches GitHub. With the new tests and original manifest: one failed (missing constraint), one passed. With candidate manifest: two passed in 0.31 seconds; Python compilation passed. The local actual framework is FastAPI 0.128.2, OpenTelemetry API 1.42.1, Starlette 0.50.0, httpx 0.28.1, pytest 9.0.2, packaging 25.0. GitHub and PyPI DNS lookup unavailable in the local environment, so the exact failing and restored dependency combination was not installed or executed locally. This local run verifies the manifest and portable real-request regression, not the exact hosted runtime repair. The existing actual API, browser, installation, upload and language workflows remain unchanged and must run on the new commit. No redundant manual dispatch.

Tested blob identities:
- requirements.txt b8ef20de3717e4f81d8d2ecb77083605af635b00
- tests/test_asgi_dependency_compatibility.py 56d737550b84a1e98dbb4c887a69fa7ef89147bb

Do not claim the previous checkpoint passed, or close any release gate. Once actual fresh installation and API requests are healthy again, resume language-quality and wider provider/acoustic/resource validation. Version remains 0.3.0.
