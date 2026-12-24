# Standalone submission storage failures — 2026-11-29

Parent 5af932061cb4d58998a3d33f76999d272c7fb705; draft PR #2. Read V1-RELEASE-GATES.md and the preceding batch-reservation-rollback evidence before work. Parent PR workflow 46233287176 completed successfully.

## Correction
Standalone upload preparation previously returned uncontrolled errors when spool seek, read or close, destination opening or reservation directory creation raised OSError. In particular, close occurred after the old rollback scope, leaving a reserved job and copied input with no worker scheduled. Link directory failures were also uncontrolled. The upload rollback now includes spool closure and maps storage OSError to HTTP 503; link reservation maps OSError to the same controlled error. Other exceptions retain their previous status, and only the owned unsubmitted job is removed. No change to batch reservations, consent, size limits, providers or model settings.

## Evidence
Local isolated FastAPI harness executed the exact two route bodies and copied _new_job, _active_count and _start_job bodies, using real temporary directories and byte streams, injected I/O errors, and controlled parser/validation/executor boundaries. Before: six failed, one passed (0.29s). After: seven passed (0.18s), including successful retry, preserved unrelated active upload and empty-file control. Python compilation passed. No actual media inference, HTTP multipart transport, full app import or browser execution in this local run. Full app regression is included in maintained tests for CI.

Exact tested route fragment Git blobs: before 88f1ca0bf6704cd850600207d271eb7b72810dea, after 0b29e7f20fa46ba9883442daed1b1c5e4ffddf7c. Test blob fba3455f9c50155bf279fe4ec806ab6f5de08842. Cleanup remains best effort when storage itself fails. Model quality, real provider access and whole-machine resource gates remain open. Version remains 0.3.0.
