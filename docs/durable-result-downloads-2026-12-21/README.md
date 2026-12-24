# Durable completed-result downloads — 21 December 2026

Exact feature parent 08222b119f65aee77aabb4b0ab81d8906e9625b9, stable
71812b370eeb49774a465331290442a817eeb49a, draft PR #2. The previous
dual-target checkpoint was compared against 2cc266c, one commit ahead,
zero behind, exactly six expected files. Independent execution of the
exact fetched result renderer with controlled DOM/detail responses went
from 3/6 parent to 6/6 candidate (both targets with failed hydration,
library result, legacy target, authoritative empty list, successful
hydration, removal of stale target). Expected-head non-force promotion
to 08222b1 succeeded; branch and PR head both confirmed.

## Reproduced defect and correction

A completed live result displayed job-scoped links. The actual job TTL
cleanup deletes in-memory job metadata and temporary exports, while the
saved library row remains. The already visible links then return 404,
even though the same transcript and all derived outputs remain saved.

Use the saved-row download route for completed receipts only when the
nonempty library ID equals the job ID; the existing server binds these
identities at completion. Unbound/mismatched IDs retain the legacy job
route. No API changes, TTL changes, resurrection of deleted records,
new access rights, or altered export content.

Recovered source archive artifact 17426729019, exact parent 2cc266c;
outer SHA256 0336ad3504e56e229f00e65dad71eab91641dd6abded7c8f44e6957f30e33bf4,
inner e1c7b3f0726a7875a64480b91027a3b44e1f51a854b3052b06c6fd56dd114cf1.
Reconstructed promoted static/index.html, app.py and bilingual browser
test; all blobs plus unchanged recovery harness match exact 08222b1.

New actual Chromium regression failed on the exact promoted source:
after actual TTL cleanup, the first visible TXT link returned HTTP404.
Candidate passed: all 13 already-visible links (five base exports,
four English and four Greek) returned HTTP200 with identical bytes
after TTL eviction, then HTTP404 after actual library deletion. Also
passed prior dual-target detail-failure browser test, single-target
completed link browser test and both bilingual/legacy API tests
(5 passed in 8.79s). These use real Chromium/ASGI/SQLite with controlled
recognition and provider inputs, not external browser HTTP or native
inference. Node recovery suite 9/9 including mismatched identity
control. Selected export/backup/deletion regressions 18 passed, six
optional browser cases skipped. Eight other maintained Node scripts
ran successfully against the locally reconstructed source; the result
deadline script was the archive-parent revision, not the promoted
revision, so no complete exact-head suite is claimed.

Tested production/test blob IDs:
- static/index.html cd70e1a62ddcbe001bfad5cacfcbd7f570458ac8
- tests/test_bilingual_saved_exports.py ecf943bfa4cb93715640ec3ff40ee33879efffc3
- tests/test_saved_job_recovery.cjs d0699126cafe9800eed9101aa1689c4f99d11e84

## Actual model failure investigation

Independent parent run 50778685700: API Python 3.11/3.13, fresh Linux,
actual upload, long Greek structural summary and translation jobs
succeeded; ordinary summary job 156700633157 and combined verifier
156719770733 failed. Actual logs identify the short Greek
quotation/correction case (210.799 s). Downloaded artifact 17428564911,
outer SHA256 a2555104eb0768f0504a5a12d610141c67e37ba34f8f9184bbe45c55140c8a5d.
The report binds the exact parent and actual Qwen3 4B. Model returned
four near-copy sentences (857 chars, ceiling 644), duplicating room
and confirmation details. The unchanged admission guard correctly
rejected the summary while preserving source and exports. Prior
count-aware grammar, soft-average and quotation-specific prompt
experiments already exist; do not rerun them blindly. No fresh native
inference, semantic approval or Greek summary fix in this checkpoint.

Direct Git DNS and local native Ollama remain unavailable. New UI
checkpoint isolated to avoid unnecessary full hosted model runs; verify
latest head and scope before promotion. No version, model, provider
policy, resource threshold or release acceptance change.
