# Saved summaries and chapter navigation — 2026-12-16

Base: exact draft PR #2 head b656a553bed939c59d640229550f9dcf38001d48; master 71812b370eeb49774a465331290442a817eeb49a. Re-read release gates and continuation 7777835993. The exact-head Independent QA run [49752105920](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49752105920) failed in actual translation (8 automatic passes, 2 review, 2 error) and short summaries (4/5 structural, Greek quotation/correction oversized; long Greek shard structurally passed). Combined summary coverage correctly failed. Platform, fresh Linux installation, upload, browser and archive workflows passed at this parent; no semantic approval. The previous long-Greek correction is on its own isolated branch and is not included here.

## User-facing gap and change

A job displayed a summary as plain text with noninteractive chapter timestamps, and reopening a saved transcript in the library showed only summary download links. There was no in-app way to read a saved summary or navigate its chapters to the original spoken segment. This candidate uses one literal-text DOM renderer for both job results and saved library records. Chapter buttons resolve exact source-start timestamps, identify the corresponding segment, open the correct editor page and focus its text. For overlapping/equal source starts the first exact match is used, explicitly showing that segment number; a missing timestamp does not navigate. Result-to-editor jumps check the fetched source binding again. The saved draft notice distinguishes generated content from verified source and unsaved edits; in-editor jumps preserve unsaved changes. Refresh on save/highlight regeneration and clear on deletion; title-only edits retain the summary, source edits use the unchanged backend invalidation policy. Legacy empty objects are hidden. HTML-like generated text remains literal, the existing 100-marker limitation remains visible, and canonical storage/exports and model behavior are unchanged.

## Actual verification

Recovered candidate archive artifact 16975849117 (outer ZIP SHA256 68c407cf30e46653b918064f0dc4ff343d082e4e99b527f6b0942617697d857d, inner source ZIP SHA256 9c9855cc6a7cbc4dbf758fb0b71ab3a5c898e08b30c191badbcb95e874689e8c); manifest binds exact parent. Local direct Git DNS failed; source was obtained via the permitted connector artifact. Parent Chromium test failed because the structured chapter UI did not exist. Candidate passed real Chromium 144.0.7559.96 with actual FastAPI TestClient routes, worker, SQLite and exports. Browser network navigation was blocked by the local administrator; the isolated test instead uses the actual page's DOM/JS and a test-only in-process fetch-to-ASGI bridge, not browser HTTP, CORS or multipart transport. External caption and model boundaries in the constructed 35-segment case are controlled fixtures; no new native recognition/model execution is claimed.

The regression covers result and saved-library chapter navigation across 30-row pagination, exact focus, Greek text and literal markup, retention of unsaved text, rename preserving output, reload from durable library, 390/320-pixel widths, saved text invalidating summary and exports, legacy empty summary, and no JS page errors. The test also independently ingested four retained actual model summary records (English and Greek) from [artifact 16978041624](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49752105920/artifacts/16978041624), verified ZIP SHA256 9764512d0e607a48c1e717539f7bde316250a8c9f56fbe18a94bea7519e321fd and source head, backed up five records and restored to a fresh SQLite file, cleared live jobs, searched/reopened all four actual summaries and checked nine chapter-to-source bindings and unchanged JSON downloads. This is actual-output presentation/persistence verification only; the Greek failed case remains failed and none of these outputs has acquired semantic approval.

Final exact local command (78 passed in 19.37 seconds):
```sh
LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium \
LINKSCRIBE_SUMMARY_ARTIFACT=/path/to/github-actions-artifact-16978041624.zip \
PYTHONPATH=. pytest -q tests/test_saved_summary_browser.py tests/test_browser_install_retry.py \
  tests/test_summary_chapter_span.py tests/test_highlight_speaker_presentation.py \
  tests/test_summary_content.py tests/test_summary_boundaries.py
```
Default unit collection skips this optional browser test unless a browser executable is explicitly supplied. Existing browser QA workflow now explicitly supplies its installed Chromium and runs this test before its unchanged actual upload/browser suite. Workflow YAML parsed; added shell body passes bash -n, parent and candidate UI regression outcomes retained here. The first artifact-inclusive test exceeded the local tool deadline because of repeated smooth-scroll interactions at mobile width; the final test retains actual user clicks in the constructed workflow and exercises the retained real-output chapter callbacks in the desktop DOM without waiting for scroll animation. No acceptance criterion was relaxed.

Exact locally tested Git blob identities:
- static/index.html: dfb5b49de655d7d7ede3e581461306ae68915fac
- tests/test_saved_summary_browser.py: a92ef19ff2bf8f2080b0bcdfe0c86babee3518ab
- .github/workflows/browser-qa.yml: 54fb5cc6585576b6260b65b3c78c906397c2144e

Isolated review checkpoint avoids redundant hosted language inference on unchanged model code; native network/browser suite has not been rerun on this candidate. Ready for consolidation with an integrated candidate after checking exact current head. Semantic language/ASR quality, broader providers/speakers, and full-machine resource fit still require work. No release gate closed or weakened, version stays 0.3.0.
