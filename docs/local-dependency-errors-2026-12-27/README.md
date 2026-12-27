# Local dependency failure admission — 2026-12-27

Parent b7c23db02770b5f703b88ae36406d965e281c898, isolated review branch. Feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES and prior evidence before selecting work.

Local native dependencies are unavailable: PyAV, faster-whisper and yt-dlp. The exact current app misclassified missing PyAV as corrupt media, missing caption support as unavailable captions, and missing downloader as generic processing failure. Missing recognition imports escaped as ModuleNotFoundError. Fix only import boundaries with fixed safe messages; preserve normal media errors, provider access restrictions, Smart fallback and model options. No requirements, limits, or release gates changed.

Reconstructed app.py, batch_store.py, library.py and library_backup.py from the verified 4fd493d archive (artifact 17728649153) and current GitHub contents; exact parent blob IDs verified. Other modules are archived rather than assumed current.

Focused parent: 7 failures, 1 pass. Candidate: 74 passes in 1.91s, including all 8 focused cases, actual multipart WAV, link endpoints, worker and job status, offline model loading, retained provider failures, caption admission/language and upload spooling. Missing imports injected deterministically for regression; no native inference.

Command: python -m pytest -q tests/test_local_dependency_errors.py tests/test_offline_model_loading.py tests/test_provider_failure_messages.py tests/test_caption_admission.py tests/test_media_upload_spool.py tests/test_caption_language_admission.py

Candidate app blob 1e2d234b07e4817dc855afcbff37dbf78ff24bb1; test blob 5295d011acba0c5decdfc20530b85e2691e940b9.

Hosted feature runs 51499765913, 51499765877, 51499765900, 51499765927 and PR run 51499775348 remain failed. Fresh job logs for 159211952554, 159155250176, 159155250017, 159155250522 return HTTP 404 BlobNotFound. No blind rerun. Broader local suites hit missing native imports or timed out; no full suite pass claimed. Git transport DNS unavailable. No new native accuracy, full integration, packaging or resource qualification. Version unchanged.
