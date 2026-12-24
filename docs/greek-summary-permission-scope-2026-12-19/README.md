# Greek summary: explicit presentation permission scope

Date: 2026-12-19. Tested parent: 2d6792dfcf385c871d75294eb960001853f901c1. Review-only checkpoint.

## Actual failure

Independent LinkScribe QA run [50480732480](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50480732480), long Greek artifact 17308970356:
outer ZIP SHA256 009d658f39d6aa6ced3d29ed4e0b579915fecde18f938c0b79a6bf9415e0a9ee;
summary-evaluation.json SHA256 453eb642a378b558942f23048f0bf5240d4c7527361b390637595d280e55a515.
The structurally passing generated summary stated “54 εικόνες με ελεύθερη χρήση” despite the original granting those images permission for the specific public presentation. A later appended verbatim excerpt did not make the earlier generated claim accurate. The native run took 1702.522 seconds for the case.

## Implementation and verification

Reject this explicitly count-bound unqualified Greek claim before appending verbatim source excerpts, for both direct and hierarchical summary results. Do not retry inference or silently rewrite the text. Qualified statements, ambiguous or quoted source, questions, different counts, and detected conflicting source claims are not rejected by this narrow check.

Recovered exact candidate archive 17307012307 (outer SHA256 0473e5e7500946a8fa20058dd87ea1505fe84899e4b6aaae62b061e484305259; inner source ZIP SHA256 89a3cc249378ab48785847e67a069cedb5ff3d00dbef4c23f86831d2d23b8fa6). Parent enhancements.py Git blob 093e239af951203e1648a101520949723590bf14 and SHA256 31a40bd4148675ea7eb9c7f0ef7c052d348ad851f14b44cfda569bef12386dfb match actual native source evidence.

Exact local replay of all 33 recorded transport calls (22 inference and 11 control), including model, payload, timeout and captured unload response: parent reproduced the complete saved summary exactly; candidate rejected the unrestricted-use statement after the same requests, preserved source, and unloaded. This is replay, not fresh inference. Focused 15 tests passed; combined summary and short speaker-overlap regression 610 passed, 1 skipped, 12 subtests passed. Local tested source blob 8170fea5adf3b7bf7acc34e2b3b728f7e03c857c; test blob 6259b3269bd8c5e25fda2028c669ac9dd46ff79b.

Exact-parent platform tests, candidate archive, browser and fixed-text speaker pipeline succeeded (push runs 50480732558, 50480732470, 50480732493, 50480732479; PR tests 50480736984). Independent QA failed. No fresh native speech or AI inference claimed for this checkpoint.

## Limitations

This guard is deliberately narrow; it is not a general semantic/permission classifier, nor does it correct other Greek errors. It can reject a generated result rather than produce a correct one. The application preserves original speech through the existing optional-enhancement failure path. Do not count this as bilingual quality approval. No resource/acceptance gate changed. Staged separately to avoid unnecessary expensive native reruns; refresh affected exact-source speaker plans before integrating. Version remains 0.3.0. Further work needs a different model/architecture strategy, not another prompt-only iteration.
