# Recovered exact historical speaker constructor verification — 30 November 2026

[Hosted run 46126494171](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46126494171), job 140922130930, completed successfully on 28 November at exact commit `11e336577c7980f8da9dd817f265472596347a48`. Artifact [15254889987](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46126494171/artifacts/15254889987) ZIP SHA-256 `700c5562d5ec95ccd27d75b3018bc451b48caebec8781e33c9c39f363180154b` matched GitHub's published digest. This recovers the result of the constructor-contract correction; the earlier failed run and original plan remain intact.

The offline [replay script](replay.py) executed successfully against the downloaded archive, using the unchanged historical checker and score source, whose hashes match the frozen plan. It independently decoded the exact 34.635-second WAV PCM and verified all four original FLAC hashes, pinned model identities recorded by the worker, the original acoustic score, 166 resource samples and their member RSS sums, original record from separate-process SQLite, durable exported copies, nested transcript ZIP members, backup payload SHA and exact record equality, and read-only SQLite integrity plus stored segments and plain text.

| Measurement | Recovered/recomputed result |
|---|---|
| Actual worker elapsed including controller | 17.4787 s |
| Peak owned process-group RSS | 1,193,730,048 bytes (1138.4 MiB) |
| Sample count | 166 complete |
| Acoustic core assignment | 221/258 (85.66%) |
| Permutation-matched purity among assigned samples | 100% |
| Saved speaker groups | 21, of which 8 explicitly unknown |
| Exports and backup | Five exports matched hashes and durable copies; backup exact record |
| SQLite integrity | ok |

Replay command: `python docs/speaker-constructor-hosted-verification-2026-11-30/replay.py /path/to/github-actions-artifact-15254889987.zip`. Requires the existing project test dependencies including NumPy/SciPy. No model execution or network access occurs during replay.

Historical scope only: already-exposed constructed English two-reader fixture, no new inference or fresh holdout. The actual run requested neither translation nor summary. Four-CPU launch affinity is reported; effective native thread counts are not measured. Process-group RSS excludes unrelated processes and is not whole-machine fit. Timing, broad speaker accuracy, natural meetings, Greek speakers, and release gates remain unapproved. Several application files have changed since that historical commit; current asr_timing.py and diarization.py match the historical plan, but this is not an exact-current-head speaker test.

Isolated documentation/evidence branch avoids modifying the currently running language-candidate workflows. No new hosted job was dispatched for this replay.
