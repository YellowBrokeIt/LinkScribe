# 2026-12-17 — Search saved bilingual translations

Base feature head e6e90932ca3e5be61986dd9f2b96098f5188df39. Recovered actual source artifact 17060652016; manifest commit matches and inner source ZIP SHA256 b3c530b2de141969d5390eade74ec503ac588ec75cec5126af3a40c2e68d319b verified. Direct Git DNS unavailable.

The existing searchable library only matched title and original speech, so a Greek query against an English recording with a saved Greek translation (or the reverse) could not find the record. Candidate extends literal Unicode/Greek-tonos search to structurally admitted saved translation text, retaining the editor's independent damaged-target fallback. No raw JSON key or speaker metadata matches, no cross-target phrase matches, no data/schema changes. Source/title matches skip translation decoding. The existing original-source preview stays unchanged. Editing source invalidates the search result for the removed translation; rename and validated backup restore preserve it.

Parent: six selected controls failed across UTF-8/UTF-16LE/UTF-16BE. Candidate: 23/23 focused, including real Chromium through the existing ASGI bridge, native retained artifact and restoration. First browser test had an ambiguous accessible-name selector (segment 1 vs 10–19); fixed with exact=True; all assertions then passed. Combined suite: 131 passed, 1 skipped (older optional artifact not supplied), 30.39s.

```sh
PYTHONPATH=.:tests LINKSCRIBE_SEARCH_TRANSLATION_ARTIFACT=/mnt/data/github-actions-artifact-17062136208.zip LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium pytest -q tests/test_library_translation_search.py tests/test_library_unicode_search.py tests/test_library_greek_tonos_search.py tests/test_library_paging.py tests/test_library_search_cache_damage.py tests/test_library_seek_index.py tests/test_library_title_only_edit.py tests/test_library_duplicate_json_keys.py tests/test_bilingual_saved_exports.py
```

Actual native artifact 17062136208 SHA256 6de7ea817f94f3826616388c6d4a97acc3c7dc1a67b86a751d6c24f0c62b53c2: all twelve original records, ten translated outputs searchable after backup and restore, two failed cases remain absent. No semantic approval: exact-head translation run 49931742666 remains 8 automatic passes, 2 review, 2 errors; actual object/time retry copied English, long archive changed completed action into decision. Both actual summary jobs and combined coverage passed structurally. Provider run 49931742621 artifact 17061705779: all four ordinary links failed before ASR (two YouTube player-response failures, Vimeo login, Dailymotion no downloadable formats); mixed batch and positive-record restart not exercised, owned silence/noise passed. No access bypass. Exact-head browser, platform, archive, fresh Linux and real upload passed.

Tested blob SHA:
- library.py 959630324e2732f6b3e1f382a5f5436b90afa80d
- static/index.html 53d6636d804d9f055f71cebab410f240a9af22e5
- tests/test_library_translation_search.py 72a6930d93746daa144e7fa8bb02dd65130528d8

Isolated review branch to avoid redundant native jobs; expected review head checked before each sequential file write and original feature branch unchanged. Search scans validated translations on nonmatching records; large-library latency and whole-machine memory not yet qualified. Browser uses ASGI bridge, not full network HTTP. No native model changes, no weakened gates or version change; integrate only after comparing newest feature head. Next: integrate validated search and add hosted browser control, preserve active runs; continue actual provider, ASR/speaker, language and resource qualification.
