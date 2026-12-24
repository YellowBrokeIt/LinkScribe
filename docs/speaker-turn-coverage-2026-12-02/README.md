# Acoustic turn coverage — 2 December 2026

Exact parent `c5f2530a2874bd42d2c1c59921bbfd154377ca5a`, draft PR #2. The parent platform workflow [46939255278](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46939255278) completed successfully.

## Reproduced defect and correction

The default window builder intentionally omits near-duplicate tail windows to avoid inflating independent cluster support. The turn builder nevertheless extended the last speaker label to the end of the speech region, even where no window had been encoded. For a synthetic 2.6-second speech region the actual default builder supplied only a 2.5-second window, but the parent labelled the whole 2.6 seconds. Other supported default cases extended labels by nearly 0.625 seconds. The turn builder also accepted missing leading evidence, gaps, duplicated/reversed windows and out-of-region coordinates.

The candidate restricts the last label to the last encoded window; a remaining representable tail is explicitly unassigned (reason `uncovered_acoustic_tail`, null scores), using the existing unknown-speaker warning path. It rejects invalid ordered/contiguous window geometry and clamps estimated transitions to the overlap between adjacent windows. Fully covered default geometry, encoder inputs, independent cluster support, thresholds, source text and word timing are unchanged. This may conservatively reduce assigned coverage and requires a new actual acoustic evaluation against the unchanged gate; no acoustic accuracy improvement is claimed.

## Local verification

Direct Git checkout failed DNS. Isolated Python harnesses executed the exact configuration, window builder and parent/candidate turn-builder source blocks fetched by GitHub at the immutable parent, with the same new repository regression test. Source fingerprints matched before publishing.

- Parent: 12 failed, 6 passed (0.12 s).
- Candidate: 18 passed (0.07 s), including 500 seeded random supported window configurations; six fully covered controls; three missing-tail controls; seven malformed geometries; one unequal-overlap control.
- The randomized checks verify the rounded output partitions the region without gaps or nonpositive durations and that every labelled turn remains inside its supporting window.

Tested SHA-256: parent turn block b62ba5d40533ccbec939908427709cf32217eaf699eeb7a943c6c5cb7231661a; candidate 4e5b2ee452a0fe9112ba154f1f0ed408ce5ae4d9d7a9cbaa842e4a11a2cae473; test 6036666f08e24feee5e14b60e94c7b0227812bc7d454c7e93262378ad9c54585. FNV-1a fingerprints 01abe097, fad67db7, e68897f4 respectively.

No live inference, application integration or whole-machine resource approval. No manual hosted rerun dispatched. All semantic, provider, resource and acoustic release gates remain open.
