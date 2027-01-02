# Fixed-text timing feature scan memory — 2027-01-02

Parent 4da1d7151449bb2f79a2646d21a6f40beff8ce81; feature/draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Parent is 239 commits ahead and zero behind feature. Read the release gates and parent repeat PCM admission/resource record. Recovered archive 149986a from Library and applied exact repository diff to asr_timing.py; reconstructed parent blob 5ab750b6f537185c22897a2cde530d1375ae0888.

The fixed-text timing adapter's finite feature check allocated a complete boolean matrix in addition to the feature matrix. Validate in 4096-frame slices without renormalizing features or changing validity, word timing, model selection, source policy or acceptance criteria. No change to recognition or optional failure policy.

New tests exercise actual adapter code with constructed native boundaries, real NumPy, C/F/strided matrices and NaN/positive/negative infinity in the partial tail. Parent 0/12 bounded-memory assertions pass (both versions still correctly reject invalid data); candidate 12/12. Combined 62/62 passed in 0.59 s, 1.55 s wall, 114576 KiB max RSS, exit 0.
Command: PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /usr/bin/time -v python -m pytest -q tests/test_timing_frontend_scan.py tests/test_timing_conflict_frontier.py tests/test_timing_word_record_shape.py tests/test_timing_word_container_admission.py
Unchanged regression blobs: 80fcc7e4c722c1d4a2cf51c3d977f4b5634077c3, 0630a7d55e243f9fce2c1ccf2f0ff639cb16731c, cbde78859091d82deb9b526d7fd6d887d42bec2f, respectively, independently matched remote metadata. Candidate blob 9af1298331fc6cee77539ff6b17eaebeb02496f0; test blob cb16e583053877b9b65d93c07a6d813ad546deb4.

## Maximum-duration feature validation probe

Execute the accompanying Python probe against exact parent and candidate, separately, with /usr/bin/time -v. It compiles only the actual production admission expression, creates a real 128 x 720001 float32 matrix (368640512 bytes), and observes actual NumPy isfinite arguments. It does NOT run the full frontend, allocate a full audio recording, execute native inference or qualify whole-machine resource limits. Both scans check all 92160128 features, accept finite features and reject a NaN in the last feature.

| Observation | Parent | Candidate |
|---|---:|---:|
| Maximum boolean-mask elements per call | 92160128 | 524288 |
| Calls per complete scan | 1 | 176 |
| Finite elapsed seconds | 0.0524 | 0.0298 |
| Invalid elapsed seconds | 0.0263 | 0.0299 |
| Peak process RSS (KiB, /usr/bin/time) | 547492 | 457724 |

Observed RSS reduction 89768 KiB (~87.7 MiB) in separate single-process probes; no general latency claim. Full native feature extraction and inference may allocate additional memory not measured here.

## Blockers and status

Git clone DNS resolution failed; av, faster_whisper, ctranslate2 and yt_dlp absent. Four exact feature-head push workflows remain failed (51499765927, 51499765877, 51499765900, 51499765913); tried Ubuntu job 159211952554 log retrieval again, returned HTTP404 BlobNotFound at 10:22:10 UTC. No redundant hosted job dispatched. Existing cumulative review branch advanced by expected-head check, feature/draft PR and stable branch untouched. No release gate closed; no version change.
