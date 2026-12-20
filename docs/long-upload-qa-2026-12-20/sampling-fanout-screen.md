# Two-hour ASR follow-up: native fallback sampling screen (2026-12-20)

Feature PR head at start: 4292107964e5327707ccbfa0a7491f063f792c2b.
This isolated diagnostic child of 883d627250ad68727a489531ed4fd22d7c56862c
does not modify app defaults or release requirements.

Actual [second two-hour run](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50586008935/job/156089306423):
43 hosted focused tests passed, then native worker timed out at 1500.665967426 s.
Independently downloaded artifact 17350408041, SHA-256
8838e430f8d648928ab4d57e49da2efda3022c3a356269b0c35d55413005b8ae,
matched upload digest. The exact two-hour file's SHA-256 was
afdc6daa287fa4763f0937ac4c645c0b542a8609d18eb2e015ef8dbe1bea9eb5.
This differs from the earlier generated file; memory comparisons are across
separate generated runs, not an identical-file A/B.

Worker RSS fell from the first run's 7410057216 bytes to 2396045312 bytes
(67.66% reduction), below the 6 GiB limit in the second attempt; cgroup peak
2411225088 bytes, zero max/oom/oom_kill events and zero swap. Kernel cap
7838314496 bytes. No final transcript, exports or restart.
Bounded frontend completed around 05:28:40 UTC. Native seek at deadline was
58:23.640, only about 49% of the audio. Actual logs show 137 windows started,
493 compression-threshold failures (0.0:91, 0.2:86, 0.4:84, 0.6:82, 0.8:77,
1.0:73), no log-probability threshold failures. Worker CPU user 2835.25s,
system 434.96s. These are counts of logged threshold failures, not unique
windows or necessarily distinct retries. Repeated synthetic filler plausibly
triggers this path; the logs establish expensive fallback, not its accuracy
or the cause of each failure.

The new isolated screen reconstructs the first block with the existing
generator and slices up to 180 seconds at a whole utterance boundary.
Both actual default Small CPU inference processes use the same verified
model pin, source hash, seed, normal app recognition, beam and retry thresholds.
Only the sampling fanout changes, from the native default best_of=5 to 1,
which affects nonzero-temperature candidate sampling. Both run under the
original cgroup cap and zero swap, with 420s per-variant outer deadlines.
The comparison additionally requires both marker checks, unchanged request
arguments, no warnings, 6 GiB process RSS, no added total word edits or
deletions and at least 15% runtime reduction. Full transcripts and actual
logs retained. This is a conservative development screen, not proof of
natural-speech accuracy or full two-hour equivalence. No reference words are
sent to inference. Reconstructed audio identity to the original hosted
prefix cannot be established because the full audio was not retained;
both experiment variants receive exactly the same new audio.

Local tests: 16 passed, syntax compiled; actual retained log independently
parsed by the new helper with the counts above. No local native execution:
direct git DNS unavailable, and native model dependencies not established.
Locally tested blobs: e8c3958d2d8c6e5db434d135688623275e37a235
and 25e1932b7c3894bce51e2d401a830877c054f212.
Candidate model behavior not yet verified. Do not dispatch another full
two-hour run until a meaningful speed candidate passes this screen and
broader quality checks. The production version remains 0.3.0.
