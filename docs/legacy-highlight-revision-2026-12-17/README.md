# Legacy saved-highlight revision protection — 2026-12-17

Integrated the previously tested review commits 86e0832 and 910fd14 into feature/linkscribe-v03-reliability by expected-head fast-forward from 050bae7 after all five exact parent workflows completed. Verified all four tested code blobs against their evidence. Current parent 910fd140acb62088f42b1a77b18fa3b2b63fb46d. No stable branch changes.

## Reproduction and correction

The optional revision on the saved-highlight API kept older clients working, but its no-revision path did not enforce the same snapshot/receipt contract. Two real FastAPI/SQLite interleaving tests reproduced this: a title edit during selection returned 200 and saved highlights against a different revision; a title edit immediately after commit returned 200 with a newer revision as if it were the request's receipt. Both now return 409, without overwriting the editor's record. Existing clients omitting the parameter still succeed without a concurrent change. The supplied revision remains checked before selection; all requests now bind to the exact server-read snapshot at write time and verify the exact committed receipt afterward. No API signature or source-highlight selection rules changed.

## Local verification

Recovered candidate artifact 17083507270 (inner SHA-256 ced51599b673d420201f3b30d7add7e7fdda6bf7b8bb2a4afa2ce04a34026f6a), verified original app and test blobs against parent, reconstructed the intervening production enhancements.py and verified e6f8f2788fe5bbb13b37ca059d88a4d1ec5889b6. The two intervening ASR checker files and new color request test are unchanged by this patch and were not needed by the selected suite.

Parent with new controls: 2 failed, 3 passed, 4 deselected.
Candidate command: PYTHONPATH=. pytest -q tests/test_saved_highlight_revision.py tests/test_highlight_refresh_race.py tests/test_highlight*.py tests/test_library*.py tests/test_saved_local_generation.py --disable-warnings
Result: 585 passed, 10 skipped in 12.42s (optional browser/retained artifact tests not run).

Tested Git blobs:
- app.py 05077318cc6df57e5f0a077410d1035c74997e2f
- tests/test_saved_highlight_revision.py 670e5b330a627cc512518cc91699180ad0103ecf
- tests/test_highlight_refresh_race.py e6f4a721cd5d116305556e114808f5b5fe2a4fde

Direct git access failed DNS and Ollama is absent in this environment. No fresh native speech/translation/summary or browser evaluation for this patch. Publish as isolated review checkpoint while the newly integrated feature head runs hosted QA; no extra inference job dispatched. No version or gate change. Pending generation restart durability and actual language/speaker/provider/whole-machine gates remain open.
