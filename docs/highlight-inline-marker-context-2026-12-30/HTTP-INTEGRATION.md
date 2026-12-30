# Inline caption context: HTTP follow-up

After publishing cb1f67de8625fe5367b17245ebe0915c887d1be8, recovered exact GitHub versions of library.py (227d9f751a3fd177c7dccd7631de622a877f799e), batch_store.py (3922ba318db2b47bf604af22a9f2ddd450faa52a) and library_backup.py (d93769ccb527f7e785aa8bf1d2b203b1134c366d), using verified historical archive and line splices, checked with git hash-object. Candidate source_highlights.py d4231d6ec3bbd7eea785edab478a65e834527fb0. Historical app.py a69e144e11edc86e01e09c6cfa2144a4a43f6670; other surrounding modules remain historical.

New test tests/test_highlight_inline_marker_http.py uses actual ASGI endpoints and SQLite with controlled caption acquisition and synchronous worker scheduling. Both English and Greek cases preserve antecedent plus literal marker and dependent text, exact timestamps, JSON/Markdown/ZIP consistency, and invalidate/rebuild highlights after edits. Backup restore to another SQLite file and clearing in-memory jobs preserves complete edited record and exports. Parent selector 0/2 (both fail missing antecedent); candidate 2/2. Combined command:

    python -m pytest -q tests/test_highlight_inline_marker_http.py tests/test_highlight_inline_marker_context.py tests/test_highlights_integration.py tests/test_highlight_count_context.py tests/test_backup_validation.py tests/test_batch_saved_record_recovery.py

112 passed in 4.76s. Test blob ee036c58a27133fcb1f5706eda59a1610239f3d4.

No live acquisition, browser, OS restart, speech inference, or entire current runtime claimed. No hosted rerun, no changed release requirement. Version remains 0.3.0.
