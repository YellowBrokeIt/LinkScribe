# Recovered runtime: actual HTTP and process restart follow-up — 2026-12-30

Base a72b4ecd2cbbeab29c2dbfb14e68c22f815fdf94. All imported top-level application Python modules exercised here were matched to the current GitHub tree (including recovered current library, backup, Marian and newly patched app); unchanged test_process_restart_workflow.py blob 22e6640d8dfc766f3be5a76ccd2cc40bd5157117. The local archive's static HTML and installer are historical, so this is not full exact-tree or browser qualification.

Executed both unchanged tests separately with real Uvicorn processes, worker pool, loopback HTTP, multipart uploads, SQLite and ZIP files:

- test_real_http_upload_link_batch_restart_and_restore: 1 passed in 18.10s, command elapsed 26.46s, maximum process RSS 140316 KiB. Distinct server PIDs, real owned WAV fixture, controlled ASR, provider, speaker and language-model boundaries. Saved bilingual transcripts, summary chapters, highlights, speaker labels, edit, accent-insensitive Greek search, mixed-success batch, identical record and ZIP contents after restart, and duplicate-safe backup restore into a third server.
- test_legacy_restore_warning_survives_real_restart: 1 passed in 15.53s, command elapsed 26.96s, max process RSS 140536 KiB. Legacy NUL warning preserved across separate processes, direct SRT rejection, TXT/JSON retained, warnings reflected in batch and cleared after supported edit.

An initial combined/outer command timed out; the two individual measured runs exited successfully. These are functional pipeline and persistence tests with controlled model/provider boundaries, not recognition or translation meaning, live-source access, whole-machine model memory or current browser qualification. No criteria weakened. Fresh binary-only PyAV download returned no matching distribution, no model files found in inspected local caches; direct git DNS failure persists. No version change, no stable or feature ref movement.
