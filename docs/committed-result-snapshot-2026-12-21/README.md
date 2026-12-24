# Committed result snapshot — 21 December 2026

Exact feature parent 07bf2650a3a8a34fcd7332b65efc5c9d78dc0bce, stable 71812b370eeb49774a465331290442a817eeb49a, draft PR #2. The preceding 07bf265 checkpoint was promoted non-force with expected head 08222b1 after checking the exact four-file comparison, the prior Chromium/ASGI/SQLite expiry evidence, and independently executing the exact fetched recovery harness (parent 8/9, candidate 9/9). PR head and unchanged stable/draft verified after promotion.

## Defect and correction

A successful saved title edit, highlights generation or local summary/translation already has the committed library record. The editor nevertheless requested it again to refresh the visible completed result. If that optional GET fails, the result loses the already-known summary and highlight details and reports them unavailable; a stalled request also delays releasing the editor controls. The app already accepts the committed record in showResults for job recovery. Reuse that same path for save and generation/highlights, keeping normal initial hydration and the revision-confirming GET after PUT. Do not reopen a hidden result when highlights complete. No new backend requests, API changes, model changes, access changes or weakening of acceptance criteria.

Actual source inspection: app.py's saved generation and highlight routes return the exact committed saved record after checking the committed revision; edit obtains its required record via GET and checks the revision before refresh. All three editor call sites now supply that snapshot.

## Verification

Executed actual fetched JavaScript result renderer, download renderer and editor event handlers in a controlled JavaScript runtime. A second GET is deliberately unavailable, with real production source sections rather than rewritten logic. Parent 2/8, candidate 8/8. Five save/highlights/summary/en/el actions retained 17 durable export links, committed details and released busy controls with exactly one mutation; the save requires one GET and the POST paths none. Source-changing save retains five base links and updated preview; another transcript is untouched; hidden result stays hidden. Also executed exact saved-job recovery harness (9/9) and exact editor read-deadline harness (7/7). The new test is registered in the maintained browser workflow. Controlled DOM/API responses are not real browser or server tests, nor native inference. Exact full application and cross-platform qualification of this new checkpoint are pending.

## Other actual investigation

Fetched the real ordinary summary job 156700633157 from run 50778685700: the Greek quotation/correction case had structural_pass false at 210.799 seconds. Existing artifact and prior evidence identify oversized near-copy. No new language model or threshold change; that failure remains. Direct Git DNS failed in this environment and no local Ollama executable is installed. No repeated costly inference dispatch. Broader Greek semantic quality, live source restrictions, acoustic/speaker quality and whole-machine resource qualification remain open. No version or release change.

Parent/candidate result harness:
- save uses the committed record without another GET: FAIL -> PASS
- highlights uses the committed record without another GET: FAIL -> PASS
- summary uses the committed record without another GET: FAIL -> PASS
- en uses the committed record without another GET: FAIL -> PASS
- el uses the committed record without another GET: FAIL -> PASS
- source-changing save clears invalidated result outputs: PASS -> PASS
- hidden result stays hidden when highlights complete: FAIL -> PASS
- another visible transcript is not refreshed: PASS -> PASS
