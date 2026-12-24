# Upload storage-write integrity — 24 December 2026

Parent: cd3769a71ddeccbb591edb89ae700975021cae62 (review/final-download-name-2026-12-24).
Draft PR #2 head at selection: c7d4f84478a0a70a7ed22924048cf0a30544b9f7.
Read release gates and continuation #8026317335 before selecting work.

The upload route counted bytes read from the incoming spool but did not check the
destination write return count. A storage boundary reporting a short or zero
write could therefore dispatch incomplete media and record a submission receipt.
Require each write to report its full chunk length. Existing OSError handling
closes the spool, removes the job reservation and partial workdir, returns 503,
and does not dispatch. No limit, provider policy or acceptance criterion changed.

## Local verification

Command: python -m pytest -q tests/test_upload_write_integrity.py

Parent: 4 passed, 4 failed (0.63 s); candidate: 8 passed (0.53 s).
Real disk-backed spools and destination files; injected short/zero writes on
either of two chunks, explicit write/close exceptions and byte-identical success.
The four short/zero cases previously failed to raise. This is controlled fault
injection, not evidence that an actual hosted disk returned a short write.
The test checks no dispatch, reservation and directory removal, closed spool,
and the existing safe 503 message. Success checks exact bytes and dispatch.

Direct Git DNS unavailable; local PyAV, yt-dlp and faster-whisper absent.
Tested the extracted production route in a minimal importable harness with
queue/origin/receipt/worker boundaries replaced; no full HTTP or native speech
result claimed. Parent and candidate route Git blob IDs (excluding trailing
newlines) matched the connector source and the actual tested copies:
- parent c10bb28e306acc7fcc678657557c57cd70912a44
- candidate 743257931ae62d641709d29c1bd8d25ba24dd716
- new regression file 174e1cff3e444c72135cc909d4c14303408c4db6
- full candidate app.py fad312cb9d70819f5c0ed7fa67dcf9a6d81be95e

Exact integrated head four push workflows still show completed/failure. Public
GitHub status reports operational but repository runner recovery is not
established. No repeated costly hosted dispatch. Preserve earlier review
checkpoints. Full application, live provider, fresh native inference, semantic,
speaker and whole-machine qualification remain open. Version stays 0.3.0.
