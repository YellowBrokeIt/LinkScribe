# Bilingual saved results and per-language exports — 2026-12-16

Base: 7487e63acfb0fc019d11865698b5fefd422c2dec. This isolated review checkpoint follows the integrated summary-navigation checkpoint without changing its active CI run.

## Reproduced defect and correction

A valid library backup may contain both English and Greek timed translations. The prior export selector only accepted a generic translation format when there was exactly one target. The original interface rendered generic links, so individual downloads for dual-target records returned 404 despite both files being present in ZIP. Both parent API regression cases failed at the new specific route. This change adds explicit en/el TXT/SRT/VTT/JSON routes for job and library records. Single-target legacy routes remain supported, ambiguous legacy dual-target routes remain rejected, and malformed or absent-target routes return 404.

Library comparison shows each saved draft alongside the exact timestamp-matched source segment, with explicit language labels, paginated rows, literal text and a warning that unsaved edits are not reflected. Completed job results use language-specific downloads. Renames preserve saved output; source changes invalidate it, including a delayed save response arriving after newer local edits.

## Actual verification

- Selected local API/export/library/salvage regression suite: 51 passed in 2.86 seconds (initial two new API regressions plus existing tests).
- Expanded five-case suite with real Chromium and ASGI/SQLite: 5 passed in 18.37 seconds. Covers all eight dual-target files, legacy single target, malformed routes, exact ZIP membership and contents, backup to fresh SQLite with cleared job cache, rename, source edit, 35-segment comparison across pages, literal markup, 320/390 px layouts, delayed-save race, and completed link UI with controlled caption/translation boundaries.
- Native retained translation artifact: workflow 49752105920 artifact 16977204403, SHA256 6736925feced37e5272196649e486ec41a8df5b1a4a110f58839d7982dab9a97. Report source b656a553bed939c59d640229550f9dcf38001d48; 8 automatic pass, 2 review, 2 error. Imported all 12 cases into real SQLite alongside one constructed record; backed up/restored 13 records. Searched/reopened all 12 in Chromium; exact stored output, source and language verified, downloadable components matched ZIP bytes for the ten cases with translations. Two failed cases remain without fabricated output. This is presentation/persistence verification, not new inference or semantic acceptance.

Reproduce from repository root with installed local dependencies:
```sh
PYTHONPATH=.:tests pytest -q tests/test_bilingual_saved_exports.py tests/test_export_selection.py tests/test_library_title_only_edit.py tests/test_translation_language_salvage.py
LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium LINKSCRIBE_TRANSLATION_ARTIFACT=/path/to/retained-translation-artifact.zip PYTHONPATH=.:tests pytest -q tests/test_bilingual_saved_exports.py
```

Browser test uses actual Chromium with an in-process ASGI fetch bridge, not full network HTTP/CORS/multipart. Controlled link case is not provider acceptance. No model or provider rules, memory limits or release gates were changed. No fresh native inference; prior semantic failures remain open. Direct Git transport unavailable (DNS); publication uses GitHub object API and blob identity checks. Isolated review branch intentionally avoids disrupting running feature-branch CI. Integrate after checking current feature head and workflow evidence; avoid duplicating expensive inference. Version remains 0.3.0.
