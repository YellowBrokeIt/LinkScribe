# Recognition status presentation follow-up — 2026-12-20

Verified feature head 4292107964e5327707ccbfa0a7491f063f792c2b and isolated progress parent fffbf468b5bce51d0c4c41b2d62cf49e9678868c (one commit ahead, no divergence). Recovered exact source candidate artifact 17335477457; outer SHA-256 87be163faf975ce12c11b0eb2ba977836bd701bb5b4c78f0170360a7ccaec7aa, inner 77e4a8ec3c73cb1f801428aef681555d1839c72d36b1ecad6ab06a58c9ae00ff.

Actual local Chromium demonstrated that the existing polite status live region rewrote identical title/detail text on every poll. Three distinct recognition stages repeated three times caused nine detail mutations instead of three, followed by completion and error transitions. New regression fails on the exact prior renderer, passes after the change. Update text only when different, preserving spinner, error styling, title and actual recognition timestamps. This is a DOM mutation/accessibility improvement, not a claim of tested screen-reader speech.

Reran the exact staged app.py and tests/test_recognition_progress.py (matching GitHub blobs 02c51325bb56d902b31f9470110018d3aa5f37fd and acd77829b7cc68e58d42783077f5247db8273a96): 8/8 pass in actual FastAPI/SQLite with controlled recognition boundaries. New real Chromium isolated production renderer 1/1; existing Node status/body and completed detail deadline regressions 9/9. A combined reconnect browser command exceeded the local command deadline after six dots; no full pass claimed. Actual HTTP browser navigation to the isolated local server was blocked by the browser administrator (ERR_BLOCKED_BY_ADMINISTRATOR), despite server health. No restriction bypass; isolated DOM test uses no network. Local native PyAV/Faster Whisper unavailable. A generated 73.5758-second owned varied speech fixture was successfully prepared for a future native screen; no native inference or end-to-end navigation result claimed.

Added the new DOM test to the maintained hosted browser step; workflow YAML parsed locally. Tested source blob fingerprints:
- static/index.html: 9014101c3ece46a79b27f52d97cb58398e81deb9
- tests/test_recognition_status_browser.py: 5ca09eb1363b03ac03d2687770cbe92f62489878
- .github/workflows/browser-qa.yml: 33b5783ab9a4ab00d56b28f3186a71f3ae986eb1

No recognition setting, acceptance threshold, feature requirement, release version, or stable branch change. The two-hour native runtime, natural bilingual semantics, broader provider coverage and whole-machine gates remain open. No untested long-recording frontend or rejected sampling candidate included.
