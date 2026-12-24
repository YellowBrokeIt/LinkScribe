# Integrated saved summaries and source evidence — 2026-12-16

## Scope and history

Re-read docs/V1-RELEASE-GATES.md and continuation 7779807086. Draft PR #2 exact feature parent b656a553bed939c59d640229550f9dcf38001d48, stable master 71812b370eeb49774a465331290442a817eeb49a. Consolidate only the disjoint, previously isolated saved summary / chapter UI checkpoint 697454f3ad45e6ee79f371b1c8033c99de13d3cf and Greek duplicate-count source evidence checkpoint 75ec178e6158b1fdb3ba1c2d3100f9900c4c6b1f. Both original commits share the exact feature parent and are retained as merge parents. No other experimental model/decoder changes, no model prompt changes and no version or release criteria change.

Parent platform/browser/candidate archive passed; independent QA [49752105920](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49752105920) failed. Read actual job logs 153266958660 (12 translation cases, 8 pass, 2 review, 2 error; objects/time and long English-to-Greek archive errors) and 153266958748 (4/5 short-shard structural summary passes, Greek quotation/correction failed). Long Greek shard and real upload and fresh install passed independently at that parent. No language-quality or release approval.

## New combined verification

Recovered source artifact 16975849117; outer ZIP SHA256 68c407cf30e46653b918064f0dc4ff343d082e4e99b527f6b0942617697d857d, inner source ZIP SHA256 9c9855cc6a7cbc4dbf758fb0b71ab3a5c898e08b30c191badbcb95e874689e8c; manifest explicitly binds parent. Direct Git DNS unavailable; reconstructed both patches and independently checked local Git blob identities against published branch blobs. The two production files, workflow and summary verifier/tests are exact previously isolated blobs. The browser test now additionally accepts the retained bounded long-Greek actual artifact, replays all 33 exact native transport events through the combined production summarizer, verifies original segments and exact earlier Greek count evidence, and imports the corrected result alongside the four original short/English native summaries. All five outputs and the synthetic record were backed up, restored into a separate SQLite database, with live jobs cleared; searched and reopened in real Chromium. All 20 actual-output chapter-to-source segment bindings, complete saved prose and key points, JSON/Markdown summary exports, source segment identities and all four original long-case transcript export hashes were checked. No new native inference; no semantic approval. The existing synthetic 35-segment browser case also exercises real ASGI handlers, job worker, editor pagination/focus, literal markup, unsaved edits, title-only preservation, source-edit invalidation and 320/390px widths. Browser uses the explicit in-process ASGI bridge, not actual HTTP or CORS/multipart transport. Actual hosted browser workflow retains its full unchanged HTTP/upload test after this regression.

Exact local source artifact replay inputs:
- 16978041624 (short shard), ZIP SHA256 9764512d0e607a48c1e717539f7bde316250a8c9f56fbe18a94bea7519e321fd.
- 17015989337 (bounded long Greek), ZIP SHA256 67caa4b6257099a468d1af74e326d5d1dfa1eb78770fdd4608d246b40d924b67; independently checks recorded source head, evaluator report hash and scope cap.
- Final integrated browser regression: 1 passed in 20.54 seconds with both artifacts.
- Final selected structural regressions: 664 passed, 1 skipped (optional browser executable not set in that invocation), 12 subtests passed in 8.39 seconds.
- Initial combined candidate with the unextended browser test: 577 passed plus 12 subtests. A broader library/backup suite exceeded the local execution deadline and did not finish; no aggregate result claimed.
- Local native dependencies (PyAV, Faster Whisper, CTranslate2, yt-dlp and others) are unavailable; full platform, real network and fresh native candidate validation must be hosted.

Reproduce from repository root with locally downloaded artifacts:
```sh
PYTHONPATH=.:tests LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium \
LINKSCRIBE_SUMMARY_ARTIFACT=/path/to/github-actions-artifact-16978041624.zip \
LINKSCRIBE_LONG_SUMMARY_ARTIFACT=/path/to/github-actions-artifact-17015989337.zip \
python -m pytest -q tests/test_saved_summary_browser.py

PYTHONPATH=.:tests python -m pytest -q tests/test_*summary*.py \
tests/test_browser_install_retry.py tests/test_highlight_speaker_presentation.py \
tests/test_library_title_only_edit.py tests/test_library_edit_conflicts.py \
tests/test_backup_validation.py tests/test_backup_chapter_order.py tests/test_backup_temporal_alignment.py
```

Local tested Git blob identities:
- .github/workflows/browser-qa.yml: 54fb5cc6585576b6260b65b3c78c906397c2144e
- static/index.html: dfb5b49de655d7d7ede3e581461306ae68915fac
- tests/test_saved_summary_browser.py: 9272f977d9d2d4a0094a69db1ea47a385686e71e
- enhancements.py: b41c20cc815a4ec4fb4a12296907e582f184b157
- tests/evaluate_summary_quality.py: 4fa1d115f7ac751229c9bb71993ef3840256fcf4
- tests/test_greek_summary_duplicate_count.py: c0134514b300b52351f2c4f8c250b0c2e7ff0fd3
- tests/test_greek_summary_source_qualifications.py: 052225f8a4228cd9651cf15e5569a5e628023326

Consolidation intentionally uses one non-force expected-head update, not multiple expensive hosted cycles. No acceptance gate has closed. Generated Greek and English meaning, translation failures, broader speech/speaker/provider quality, and complete machine resource compatibility remain unresolved. The 6 GiB constrained long native run reached the cap with 2981 pressure events; it is not whole-machine approval. Version remains 0.3.0.
