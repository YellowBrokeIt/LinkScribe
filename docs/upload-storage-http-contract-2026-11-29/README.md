# Upload storage HTTP contract — 2026-11-29

Parent: 79098cb67fb25d4f9f5cf54f17b0aea3edce67e5; draft PR #2. Read V1-RELEASE-GATES.md and standalone-submission-storage-2026-11-29 evidence before work.

## Actual failed hosted workflow
[Run 46237784436](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46237784436) failed on all three OSes at tests/test_media_upload_spool.py::test_copy_failure_releases_job_directory_and_spool. Ubuntu: 975 passed, one failed, 54 subtests passed; Windows and macOS each 969 passed, one failed, six skipped, 54 subtests passed. All three actual job logs show the same changed exception: HTTPException(503, "Processing storage is unavailable.") rather than uncaught OSError. This is the intentionally controlled storage-failure response added in the parent, not a new inference or dependency failure.

## Correction and evidence
The old regression now asserts exact HTTP status and safe message while retaining all spool closure, queue and directory cleanup assertions. Added real FastAPI TestClient multipart transport regression injecting destination-open OSError, asserting exact JSON 503, no worker submission, no orphan directory, preservation of an unrelated active upload, and a successful retry with original bytes. No production code, workflow settings or release gate changed.

Local isolated harness used copied current submit_upload, Job, Batch, queue reservation/expiry and validation functions, real multipart parsing, temporary files and controlled worker boundary. FastAPI 0.128.2, Starlette 0.50.0, HTTPX 0.28.1, pytest 9.0.2. Original test blob 78c7718e98f8eee0aaa453bf8bb64da7e03a8ad6: one failed, four passed in 0.29s, reproducing CI. Corrected test blob a505642bc9829632ffa81f853d2329a82ef29e1c: six passed in 0.30s. The test source is bound by Git blob hash; this local harness is not full app import or hosted-platform verification. Actual full suite pending for the new checkpoint.

No live provider, recognition, generated-text or resource gate is approved by this correction. Version remains 0.3.0.
