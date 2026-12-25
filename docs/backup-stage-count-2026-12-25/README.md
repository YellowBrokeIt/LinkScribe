# Backup staging count — 25 December 2026

Parent 6e5f5d459bfe5ad2317d1c6c84aba3ca0ab3c4ee, 22 ahead and zero behind draft c7d4f84; continuation #8049332617.

The restore staging parser previously decoded, validated and wrote every record before discovering a mismatch with the already validated manifest count. Reject excess records before decoding them, retaining the global cap and final equality check. Valid v1/v2 archives are unaffected. Diagnostic precedence may differ for multiply invalid input.

## Local verification

Python 3.13.5, exact extracted production staging function (3906 characters, signed rolling hash -1669516306), strict JSON decoder and encoder. Actual temporary files, instrumented record-validation boundary with synthetic two-field rows, not full SQL bindings or full restore. Parent 8 passed / 4 failed; candidate 12 passed. In the zero-declared/1000-actual case the parent invoked validation 1000 times, candidate zero. Exact-count v1/v2 controls preserve bilingual spool bytes and digest; missing records and global cap still rejected. Test SHA-256 cee496b89dc1073ed0f269779592aab19550f37ead42c198f2b834f910031a96.

Direct git DNS failed; AV/Faster Whisper/yt-dlp absent locally. Ubuntu job 159211952554 log retrieval on Dec 25 returned BlobNotFound/404. Public GitHub status reported no incidents Dec 24. No redundant hosted retry. Full backup API/browser, native inference, provider access, semantic/speaker quality and whole-machine qualification remain open. No release criteria weakened or closed; version 0.3.0.
