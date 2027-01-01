# Core speech dependency discovery — 2027-01-01

## Basis
- Cumulative review parent: 0f234ad57f7c97c568b93e0ff2a83b0cd3a5db0a (review/speech-cache-destination-ownership-2027-01-01); latest dated review branch discovered by enumerating the repository branches. It is 211 commits ahead and zero behind the draft feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. PR #2 remains draft. Read docs/V1-RELEASE-GATES.md and the previous speech-cache ownership evidence before choosing this work.
- Recovered diagnostics.py from the retained archive links-source-149986a(1).zip; its Git blob exactly matches the current cumulative parent (dac6d8aee88ed25ad4fb849080a8316238b515f9).
- Checked the actual [Faster Whisper v1.2.1 requirements](https://github.com/SYSTRAN/faster-whisper/blob/v1.2.1/requirements.txt): ctranslate2, huggingface_hub, tokenizers, onnxruntime, av, tqdm. The parent diagnostics did not include tokenizers, huggingface_hub or tqdm, and checked onnxruntime only for SpeechBrain. Neither speaker route should be reported configured when its mandatory recognition stage is unavailable: the exact parent app.py forces audio for speakers and both link/upload call the recognition stage before enhancement.

## Correction
Discover all seven recognizer/declared dependency modules, including ONNX Runtime. Emit a single actionable core-speech warning listing only missing module names. Use the same admission result for both speaker backends, retaining each backend's existing additional checks, token policy, cache logic, and explicit inference_verified=false. The new warning also identifies missing modules in an actual incomplete local installation. No installation, model defaults, provider policy or acceptance criterion changed. Discovery remains a read-only spec check; it cannot detect every damaged binary, version conflict, transitive dependency failure, or actual inference error.

## Verification
Linux, Python 3.13.5. New tests use real filesystem module discovery for the seven core modules, with isolated miniature packages that raise if executed, and controlled optional services. Test controls cover each missing package in both speaker configurations, complete discovery without imports, multiple missing names, preservation of independent Ollama readiness, and no secret/path exposure. All 17 tests fail against the exact parent (including absent dependency entries, missing warnings and missing module-name detail); all 17 pass after correction. The actual local environment reports missing faster_whisper, av, ctranslate2, onnxruntime, tokenizers and does not claim speaker readiness or inference.

Combined diagnostic regression: **77 passed in 2.62 s**, elapsed 9.15 s, peak test-process RSS 149672 KiB (~146.2 MiB). Command:
`python -m pytest -q tests/test_diagnostics_speech_dependencies.py tests/test_diagnostics_cache_directory.py tests/test_diagnostics_speaker_cache_entries.py tests/test_diagnostics_namespace_presence.py tests/test_diagnostics_import_safety.py tests/test_setup_readiness_errors.py --tb=short`

Candidate production blob c986b11ecc855d94f999b5393ee3d06946747243; new test blob b6c6e821efef9a48347464a8fabcededbb59a1f3. Existing test blobs match the cumulative parent's inventory:
- test_diagnostics_cache_directory.py 5900bf7483efb8ec4f99f0c9a7fe813ab8b86fc0
- test_diagnostics_speaker_cache_entries.py 0aa0cee2441b6a4b3d7fb96025e3a8602947c189
- test_diagnostics_namespace_presence.py 5a6c3349e428fb2033938d1bfda5b0f214029222
- test_diagnostics_import_safety.py 0ebf9e995b736fa41a78ecd72614a0ac7c27c2d8 (recovered exact two-line correction)
- test_setup_readiness_errors.py 9236cb731da0d21adf072f9bb0cd6ae25354d2e5

The exact diagnostics module was exercised directly and through the archive application's HTTP test client; its simple /api/diagnostics handler matches the current parent. Other supporting modules came from the older retained source archive and have not all been rebound to the latest tree. Therefore this is selected diagnostic regression evidence, not an exact-head complete app integration, native inference or whole-machine resource claim.

## Remaining qualification blockers
Direct GitHub git access fails DNS resolution. Explicit PyPI retrieval of faster-whisper==1.2.1 again returned no matching distribution locally; the public PyPI release exists. Hosted job 159155250522 log retrieval again returned HTTP 404 BlobNotFound on this run. No redundant hosted workflow dispatched. Continue native dependency access recovery and integrated speech/translation/browser/package qualification. No release gate weakened or closed; version remains 0.3.0.
