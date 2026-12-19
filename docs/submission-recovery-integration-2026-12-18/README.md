# Consolidated submission-recovery integration — 18 December 2026

Candidate parent b37fcfc7c1d99050666f872d2cf77924f190b5a6, feature base 6bc631962017d3a97927bfeab42367ea8a92fd10. The review branch is 13 commits ahead and zero behind the draft PR before integration. The cumulative source changes are limited to the browser workflow, app.py, batch_store.py, library.py, static/index.html and their tests/evidence. No acceptance gate, version, model, provider or installation requirement changes.

Recovered exact feature source ZIP from Actions artifact 17179670976 and applied the cumulative backend and frontend patches. Independently compared Git blob hashes with the staged repository before testing:
- app.py: 6a82c1c04b519971026a744675bc75e9bf7a4230
- library.py: 39e1979c891e4e8a2bb4ec0b6f37f43e8894e284
- batch_store.py: 93f2569e7669f63699e40d4d5937f034b5de051e
- static/index.html: c3f144c791529bb08667f48a9b2f1c15de73fd74
- tests/test_submission_dispatch_rejection.py: 071b3e4633b01d4855e2ce2f6e42e16b97adf2d6
- tests/test_submission_reconnect_browser.py: 86e7adc6233b7e0cefba0737fac449b35ff3b123
- tests/test_submission_reload.py: 4249591465a396b4a651c50a35ab861813175c60

## Observed local results

- 201 selected backend/API tests passed (7.89 seconds), including the new real-executor regression (11/11). See the parent dispatch-rejection evidence. These tests were run after reconstructing the exact staged backend, before reconstructing the changed HTML.
- Real Chromium with exact cumulative HTML and latest backend: 6/6 existing manual-reconnect scenarios passed (11.61 seconds), covering link/upload/batch, known and lost acknowledgements, real ASGI multipart, SQLite, saved transcript and batch downloads, one submission per scenario. Worker execution and browser network were controlled.
- 9/9 document-replacement tests passed (18.01 seconds), covering accepted/pending/expired receipts for all three submission modes; explicit duplicate-warning confirmation, no automatic replay and restoration of earlier receipt after rejected retry. Storage adapter and transport controlled.
- Existing Node saved-batch polling 7/7 and HTTP status/body recovery 4/4 passed against the exact cumulative production HTML.
- A native loopback Chromium navigation failed with net::ERR_BLOCKED_BY_ADMINISTRATOR. Do not count this as native browser HTTP verification. Broader browser polling command timed out after five passing progress markers; no suite pass claimed. Default full pytest collection failed because yt_dlp is absent from the local environment (5351 tests collected, one collection error). Do not count this as a full suite pass.

The previous feature head's four push workflows and one PR test workflow had completed; independent QA failed, browser/platform/artifact workflows passed. Given 13 staged changes and native-browser/dependency limitations, a single consolidated expected-head fast-forward to the existing draft PR is the appropriate next verification step, not repeated independent model reruns or a release. Existing stable history must remain unchanged; full exact-head hosted results and all semantic/provider/resource gates remain open.
