# Restored-library edit compatibility — 1 December 2026

Exact parent `ffa401e1e717c95fd6d965f1fe32620be91f832b`, draft PR #2. Source artifact 15455880277 verified against published SHA-256 `cfbbb8a8f0fc9bc00d93c2f41fe58cc80f9158c21d1a9eba8c7e6e7533940e0f`; extracted source ZIP matches the manifest SHA-256 `c696cd387a26fa462d3899098c71d5fbba116c2b207fde0bc2457536ad210a0d`. Parent app, HTML and backup module Git blob hashes independently matched the connector.

## Reproduced defect and correction

A valid backup may hold a 500-character title, 25,000-character segment, 120-character speaker label or blank legacy segment. The existing editor's limits for *new* user input are 180, 5,000 and 80 characters, and changed text must be nonempty. The original edit endpoint imposed those limits even on identical stored values, blocking unrelated edits and renaming. Two actual SQLite/ZIP restore/API regressions failed with HTTP 400 on the unmodified parent; five negative controls passed.

Validate new values against unchanged editor limits, but retain identical stored values, including their whitespace. The editor sends the retained title unless explicitly changed and no longer blocks a save solely because an untouched legacy segment is blank. It synchronizes its title after saved data is refreshed. The server still rejects new over-limit/blank inputs and stale revisions. No import limits, user-input limits or existing acceptance criteria changed. Real source edits continue to invalidate stale generated content.

## Verification

- 7/7 new regression cases passed; 103 selected API, SQLite, backup, conflict, revision, search and highlight/cache tests passed on Python 3.13.
- Actual backup export, deletion, restore, rename and edit roundtrip preserve untouched source and metadata. Title-only edit preserves translation/summary; actual text edit invalidates them. Re-export and restoration reproduce the edited record exactly. All five new invalid-input controls preserve the original.
- Python compilation and inline JavaScript node syntax check passed. A maintained real-browser scenario now restores a legacy ZIP, changes another segment while preserving the original over-limit multiline title and other fields, renames and deletes the temporary record. It is not yet executed at the new head; no local browser pass claimed.
- Exact locally tested Git blobs: app.py `9ed114d4e4a771c87477106d46223264eb8ba165`; static/index.html `4f87a631f79476983ddad896840f4c7e3041363d`; tests/test_restored_library_edits.py `0bb143a4a543c0d0215bd90e378ecd96eb6ae02e`; tests/smoke_browser.py `a977318bc2ea2938eec95876acefa8b44d987010`.

## Parent hosted results and remaining blockers

Exact-parent [platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46582356967), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46582356957), [candidate installation](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46582356969) passed. Independent QA Python 3.11/3.13, fresh install and real upload jobs passed, but the actual Ollama job failed. Direct job log 142420258014 reports 12 translation cases: 6 automatic passes, 2 review flags, 4 errors, semantic quality unreviewed. Both live-source jobs failed; direct log 142419788546 reports two YouTube and one Vimeo acquisitions failed, and both restored-policy and candidate late-dialogue checks failed. No new artifact-level semantic or speech quality approval is claimed. No redundant workflows manually dispatched. Exact-new-head hosted verification and broader release gates remain open.
