# HTTP continuation — 2026-12-30

After 6554c3c, reconstructed exact current app.py and batch_store.py from the verified historical source archive (artifact 17728649153), replaying retained source splices and the final cc3f2c3 claim change. Local git blob identities:
- app.py: 870277ee55655bf923b9568590940209ce5d72b3
- batch_store.py: 3922ba318db2b47bf604af22a9f2ddd450faa52a
- library.py: 227d9f751a3fd177c7dccd7631de622a877f799e
- library_backup.py: e3bec7cfb20b5fcc6e5439501119f9fa130e1619 (historical surrounding source, not claimed current).

New test_subtitle_warning_http_restart.py uses real SQLite, real FastAPI routes and ZIP/SRT/VTT generation; clears job/batch caches and enters the ASGI lifespan twice. Valid Greek text must not retain an obsolete NUL warning; literal markup disables SRT only and is escaped in VTT; actual NUL disables both. Checks library detail, batch history/detail, actual downloads, archive membership and exact raw saved row equality. Parent library.py aed727e33d9a13b3d58bb89e85775ff7398d8111: 2 failed, 1 passed. Candidate: 3 passed. This is an in-process restart simulation, not an OS process restart or live media inference.

Combined local command:
    python -m pytest -q tests/test_batch_saved_record_recovery.py tests/test_batch_worker_snapshot_admission.py tests/test_batch_recovery_regressions.py tests/test_batch_resume_validation.py tests/test_subtitle_literal_text.py tests/test_subtitle_warning_projection.py tests/test_subtitle_warning_http_restart.py

158 passed in 8.58s. Older surrounding runtime and some historical test fixtures remain; these are not exact whole-repository results. Earlier missing subtitle helper blocker no longer occurs in these selected tests. No hosted rerun, no native speech recognition, provider acquisition, browser or package verification. No release gate changed. Version stays 0.3.0. Continue exact source/test recovery and real workflows, not isolated warning fixes indefinitely.
