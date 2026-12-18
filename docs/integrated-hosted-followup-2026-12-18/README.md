# Integrated hosted follow-up — 18 December 2026

Exact feature head: d4d952d45b05178fe074946019ea724d6c5d30e0. Source archive artifact 17231640451, inner ZIP SHA256 290039ecf61076296683a2b001af799e00cbe9fb6b14fd2d04f00e4605bac1ca, matched manifest. Independently verified parent static/index.html (c3f144c791529bb08667f48a9b2f1c15de73fd74) and test_status_poll_deadline.py (01f362bc3154412cb6fb470ffca4b6df414d15ee). No production files or gates changed.

## Browser failure and fix

Exact-head browser job 155172347339 failed nine status deadline cases: link/batch expected one fewer 15-second timer than production now uses (submission acknowledgement + status); upload fixture intercepted Fetch but production uses XHR, so no acknowledgement arrived. Corrected fixture exercises the actual production XHR event adapter with controlled EventTarget upload/header/body events, validates multipart file and receipt header, tracks acknowledgement, and checks all deadlines including submission. Retains every status read/abort, duplicate POST, exhaustion, DOM, download and zero-pending-timer assertion. No deadline or production behavior changed.

Local actual Chromium, exact production HTML, modified test blob 5bd9fde29b8b0b8235e30c83c7072df2f630170e: six header/body cases passed (21.28s), exhausted-link passed (7.55s), exhausted-batch/upload passed (14.95s). Two combined commands timed out after seven passing progress markers; all nine independently passed in split runs. Native network and full hosted browser suite not rerun here. Test fixture controlled XHR, not native upload traffic.

## Other actual hosted results

- 50306162258: Ubuntu/macOS/Windows unit/API passed.
- 50306162247: independent Python 3.11/3.13, fresh Linux install, actual file upload/Whisper/SQLite/exports, actual local Ollama translation and all six summary structural cases completed successfully. Translation evaluation artifact 17232523029: 10 automatic passes, two review flags, zero errors; meaning unapproved.
- Summary artifacts 17232236206 and 17232774067: all six structural cases pass, including long Greek photo archive (1530.098s case; 1533.864s measured run). Scoped long Greek monitor peak combined RSS 4236.3 MiB and PSS 4210.7 MiB under 6144 MiB budget. This is not whole-machine or long-media qualification. Saved long Greek prose includes explicitly identified verbatim source excerpts; structural completion is not approval of generated prose, completeness or chapter quality.
- 50306162423: exact archive and installation passed; source ZIP is not a packaged installer.
- 50306162245: all six individual acquisitions/workflows fail; five YouTube/Vimeo access failures, Dailymotion actually decodes 734.1453125 seconds (11746325 samples) but model produces invalid final segment starting 735.5400000000001 and ending 736.74, outside audio. Previous segment starts 733.86 and ends 735.5400000000001. Current interval guard correctly rejects entire invalid result. Do not silently drop speech, relax the physical bound, or count this as successful transcription. Actual silence/noise controls pass; mixed batch/restart not exercised; late-dialogue check fails. Artifacts 17231502012 and 17231266474. Investigate raw ASR behavior/model/runtime and semantic tail, not provider circumvention.

Stage this test-only repair separately to avoid redispatching the entire expensive model matrix for a fixture correction. Feature remains the exact integrated head above; draft remains open. Next work: independent semantic review, bounded ASR recovery that preserves speech and rejects hallucinated timing, targeted hosted browser validation, speaker and whole-machine gates. No release criteria weakened or closed.
