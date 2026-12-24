# Financial recovery context — 14 December 2026

Parent: cc6fecced342769e5ef785449d47fb44c8422069; draft PR #2. No release gate or version change.

## Observed failure
Actual parent-of-parent [QA run 49371533835](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49371533835), translation job 151946766245, completed 12 cases (9 automatic passes, one review, two errors). Artifact 16801780656 SHA256 c6f423f3f470930b1065994f66dd35f0f78074c09e35b51061899c254190be04 contains both original inference replies for dev-en-el-bitcoin-amounts. The protected retry preserved marker spelling but returned "Η αποχώρηση είναι [[LSAMT_B]], όχι [[LSAMT_C]]." The existing validator correctly rejected the incorrect financial relation. Its system prompt explicitly repeated the wrong Greek term and required spelling sats even though the markers already include their units. These are plausible contributors, not proof of causation.

## Candidate
For the existing whole-entry financial recovery only, use positive financial terminology instead of repeating the incorrect term. On protected retries describe the actual units associated with each marker, not their amounts, and clarify that no extra unit should be written. Keep the first request, source and masked input, numeric/financial/semantic admission, grammar and shared retry budget unchanged. Do not repair output in place.

## Verification
Recovered source ZIP 16800950450, SHA256 241c3a9352fdf0cdfb331faad41aa0a710286cc981c4921e1bdf4d324d90c432, then applied the exact intervening enhancements.py delta to match parent blob a7f4d28d8641757ea25b3c1c1230eb889e4f1576. New focused controls: parent 0/7, candidate 7/7. Both captured native replies replayed; still fails closed, successful recovery response is synthetic. All selected tests/test_translation*.py: 1207 passed in 9.75 s. Candidate code blob 2fb0884d81b417d085bf14f2af2df0791cbb3068; test blob acef003646230ef5a3bcc33bcd2b703a227a2d30. Exact parent PR platform workflow 49383598443 completed successfully on macOS, Ubuntu and Windows.

Fresh actual inference is not verified. Semantic accuracy, whole-machine resources and remaining release gates remain open. No manual hosted rerun. Source checkout was recovered from artifact because direct git DNS access failed. The local suite used the prior archive plus the verified current production delta; the latest parent test file was not independently reconstructed, so do not claim a full exact-head suite.
