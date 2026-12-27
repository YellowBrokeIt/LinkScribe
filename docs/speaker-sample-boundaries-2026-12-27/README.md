# Speaker sample-boundary integrity — 27 December 2026

Parent: bc50284deada1bc8914f72643afb4e890f25ba4f. Draft PR #2 head checked: c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Parent review branch 74 ahead, zero behind.

Recovered source artifact 17728649153; outer SHA256 25a690b37fc0d68bcd4a869645a1e4ed585d7e182344666dec5aa866ed8247a4, inner source ZIP ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc. Current diarization.py and all five existing test files used here match recovered Git blob identities. Prior code rounded labeled boundaries and uncovered tails to four decimals but used exact sample division for short regions; adjacent regions could overlap or leave a gap, and a one-sample silence gap could disappear when neighboring labels merged. Candidate preserves sample coordinates in seconds until alignment; does not change window selection, model, cluster thresholds, coverage policy, word timing, or resource limits.

Reproduction: nine newly constructed sample-geometry cases failed on exact parent, all pass on candidate. Existing window coverage assertions now require exact physical boundaries instead of rounded ones (stronger, not relaxed); 500 randomized geometry cases remain. Combined command:

```sh
python -m pytest -q tests/test_speaker_sample_boundaries.py tests/test_speaker_turn_coverage.py tests/test_speaker_evidence_bounds.py tests/test_speaker_window_budget.py tests/test_speaker_cluster_admission.py tests/test_free_diarization.py -k 'not decoder_resamples and not corrupt_audio'
```

Actual result: 85 passed, 2 deselected in 2.20s. Two PyAV decoder tests deselected because PyAV is absent locally. Candidate tested code and test blob IDs: 440450ad2f9f49b6381e7ba740309e00b5823b11, 4de635110638d43eda09c7a91375892715714d7e, a530a47916cb32b255e1056ccd998330790af878. SciPy clustering tests ran; no native audio/model inference, acoustic accuracy or full current application qualification. Current feature workflow 51499765927 Ubuntu job 159211952554 log retrieval returned HTTP404 BlobNotFound; direct Git DNS unavailable. This is a geometry fix, not semantic or diarization-quality approval. No acceptance gate weakened or closed; version remains 0.3.0.
