# Batch archive optional-highlight recovery — 2026-12-02

Parent `95ee870a36d1fe972df7bce18e3abffc15a30735`. Draft PR #2. The release gates and latest highlight-read evidence were read at this exact parent. The feature ref and PR head agreed; direct checkout failed DNS resolution, and no PR workflow runs were returned for this parent.

## Failure and repair

The earlier optional-highlight read isolation covered ordinary library reads, but the batch archive snapshot still used SELECT *. A real SQLite row with malformed UTF-8 TEXT in highlights caused sqlite3.OperationalError before the optional-data guard could run, including in the actual ZIP builder. The candidate factors the existing safe column projection into a shared _select_record helper and uses it with the existing connection in both paths. Only highlights are cast to bytes; core data errors still propagate and the strict backup reader is untouched. The WAL snapshot, per-record streaming and warning behavior remain unchanged.

## Local verification

Python 3.13.5, real SQLite databases and actual ZIP rendering with exact relevant repository function/class bodies, not a full app import or checkout.
- Parent: 3 failed, 9 passed (0.25 s); each failure was the actual SQLite highlight TEXT decoding error.
- Candidate: 12 passed (0.17 s).
- Real ZIP CRC check, both original transcripts (TXT/JSON/SRT/VTT), English translations and summaries/chapters retained; only damaged highlights omitted, with explicit warning in the manifest. Healthy highlights retained.
- Read parity for malformed TEXT/BLOB, nested JSON, stale/missing and valid Greek highlights, UTF-16 BLOB and UTF-16 LE/BE databases; raw data/revisions and journal unchanged.
- Concurrent committed edit remains invisible to an already-open WAL archive snapshot, visible to a new one. Mandatory JSON damage still propagates.
- Exact regression test Git blob: 4c1ba6502378f50bd458964393b1c754939d7757.
- UTF-8 FNV-1a function-body fingerprints checked against fetched repository source: library _connect 120059ac, _transaction fe8727fc, _row 260dadd0, parent get 86596989; candidate _select_record d9058006, get b80b6101. Batch _db 966c06b4, _read_batch 52e96379, parent archive_snapshot 7716d8e6, candidate archive_snapshot 8e48d272. Actual highlight functions: _normalize 64ae11ac, _finite_time 349fc153, _source_details 94f614fc, _excerpt 9c4d3498, validate_highlights 41bdd33f. Actual export functions/classes: ReadableError b8f72e9c, SubtitleTimingError 4fdf7b10, _millisecond_timecode 4d95b7be, _timecode 2060221e, _subtitle_interval_ms 2e22d7c8, _shown_text c92bf13f, _render_subtitles 9bc37833, _exports af0277dd, _write_transcript_zip 8f61fd27, _valid_highlights 42a99868, _write_batch_archive cd91806e, _batch_archive 623710be.

Full application import, HTTP/browser and hosted verification remain outstanding. No new model execution, resource measurement, or v1.0 approval. No acceptance gate or provider policy changed; no redundant hosted AI job manually dispatched.
