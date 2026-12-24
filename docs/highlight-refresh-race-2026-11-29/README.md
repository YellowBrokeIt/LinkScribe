# Saved-highlight response ordering — 2026-11-29

Parent: e3f1ea1c055a9c209f10431198628cc15e4c60cb; draft PR #2. Read V1-RELEASE-GATES.md and the parent warning snapshot evidence. Parent hosted PR workflow [46251968026](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46251968026) completed successfully.

The saved-highlight handler formerly read the saved record before taking the job-cache lock. An edit or deletion could complete while the handler waited for that lock, causing it to return a stale record and (for an edit) replace the current job preview and enhancement flags with old values. The handler now reads under the same lock as the editor/delete cache refresh and returns 409 when an intervening edit has cleared highlights, or 404 when the record has disappeared. Ordinary generation remains unchanged. This is not a claim that a later edit cannot occur after a response snapshot.

Local deterministic regression: 2 failures, 1 pass in 0.22 seconds before; 3 passes in 0.19 seconds after. The tests interleave an edit, deletion or no change at lock acquisition; they exercise the exact production handler using an isolated FastAPI module with controlled library and job-cache collaborators, not actual database or browser concurrency. Greek text and cache-update ordering are asserted. No model inference was repeated.

Git blob identities: original handler section (including decorator and trailing newline) cf9262dcd6f12d06ad34b3eaec175e78d572ee1d; corrected section a6142d4f79e5150feb470d46d00f9e38a8792f7b; regression test b23abf4c5cb64e030bdaf0b580eed92994c4a569; updated full app.py 632d19f20ee30a59779699da7d87c6a6c3fd0283. The published regression blob matches the locally tested file.

Full hosted application verification is pending. No release gate is weakened; version remains 0.3.0. Bilingual recognition and generated-language quality, provider compatibility and whole-machine resource approval remain open.
