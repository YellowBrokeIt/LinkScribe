# Bounded speaker model provenance and complete window evidence — 2 December 2026

Exact parent `ff37b86a43409984684b6a457ceb6ef7a3237d45`, draft PR #2. Exact-parent [platform workflow 46925274915](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46925274915) completed successfully.

## Defects and changes

The public diarization adapter hashed each cached model file using read_bytes(), allocating a buffer the size of the full checkpoint after acoustic inference. Its fingerprint read was outside the optional backend error adapter, so an unreadable checkpoint could also escape as an OSError. The candidate hashes the same files using 1 MiB chunks and converts an OSError to a readable DiarizationError; the existing enhancement wrapper translates that to EnhancementError. No cached data, file selection, SHA-256, model or access policy changed.

The acoustic projection also silently truncated mismatched decision/window sequences via zip(), potentially extending an existing speaker label across missing evidence. Invalid window region indices could discard evidence. The candidate rejects both incomplete/extra decisions and invalid region indices before generating turns. Complete valid geometry and acoustic thresholds are unchanged.

## Local verification

Direct checkout failed DNS. The exact parent and candidate functions from make_turns through the end of diarize_audio were locally executed with standard-library imports, a minimal config and mocked decoder/VAD/window generation. Exact suffix fingerprints: parent SHA-256 4d001db7f83cc2a175c88f49577f4219bce3dcc45e008d630d3c9586e1a0957c; candidate e95bf2744b5e15686d005ac5db22d85369855185b2230ec11371071bb94b2b35. Regression file SHA-256 e95d5f4cec26532ed1ad05009a03ddb69c936b2ce5064d7ee1e8d344d410b9ba. FNV-1a fingerprints b6eb3b0d, 9239ef74, 7c282110 crosschecked against source before publication.

Parent: 7 failed, 1 passed. Candidate: 8 passed. Real filesystem tests verify hash equality including empty files, chunk boundaries, exclusion of unrelated entries, bounded read sizes and a simulated I/O error. Acoustic projection tests use synthetic windows/decisions, not actual inference.

One local synthetic 64 MiB checkpoint benchmark (actual disk file, identical SHA-256 281e519df3077b557c6b03f5da83c4e8d397219259615dd7c3308f89cae8f2a6):

| Hash method | Python traced peak allocation | Wall seconds |
| --- | ---: | ---: |
| Parent full read | 64.006 MiB | 0.1806 |
| Candidate chunked read | 2.007 MiB | 0.0440 |

The memory measurement is Python tracemalloc for hashing only, not process RSS or whole-machine resource approval. Timing is a single measurement and is not a robust throughput comparison. Full app, actual acoustic inference, exact-candidate hosted verification, bilingual meaning, providers and whole-machine resource gates remain open. No manual hosted run dispatched and no acceptance requirement changed.
