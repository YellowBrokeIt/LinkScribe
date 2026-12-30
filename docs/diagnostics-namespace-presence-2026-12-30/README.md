# Setup diagnostics: abandoned namespace directories — 30 December 2026

Parent: a19109331f78ccaef9392577b2b21e3d1b893c29; draft feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES acceptance table and latest continuation comment 8209768892 before choosing work.

Real filesystem import discovery reproduced a false-positive readiness defect: an empty namespace directory had a ModuleSpec, with or without a prior import. An empty nested audio namespace was also accepted. The setup endpoint consequently omitted missing core, downloader, caption and transport warnings and could mark a selected speaker backend configured although no concrete package files existed. The fix requires a concrete origin for the requested leaf, while retaining namespace parents and no execution of package initializers. Discovery still does not establish a successful import or inference.

Recovered the exact parent diagnostics.py using source archive artifact 17728649153 (inner SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc), base blob c7018e9a298d6ce0ca6b10b6610648ab8c8a88b2, recovery manifest 274195c09ebbb389b6f147ff4ad5f915e982f3ec, verified target blob a0f7e472371b4bd8d1b4b5cf83cfe8c7ddc9afb8. The first hand transfer omitted one closing parenthesis and was rejected by the hash check; corrected bytes matched exactly before testing.

Reproduce:

    python -m pytest -q tests/test_diagnostics_namespace_presence.py
    python -m pytest -q tests/test_diagnostics_namespace_presence.py tests/test_enhancement_robustness.py tests/test_speaker_integration.py -k 'diagnostics or namespace or concrete or setup_endpoint'

Parent 3 passed / 4 failed; candidate 7/7 passed in 0.92s. Combined selected run 21 passed / 35 deselected in 1.16s. Actual filesystem discovery and ASGI diagnostics response, controlled local Ollama list. Candidate blobs: diagnostics.py dac6d8aee88ed25ad4fb849080a8316238b515f9; new test 5a6c3349e428fb2033938d1bfda5b0f214029222. Surrounding app.py a69e144e11edc86e01e09c6cfa2144a4a43f6670, enhancements.py b278f3d6a18e695146a41175fe6d188c4caf18b4 and older regression fixtures are historical archive versions, not a whole-current-runtime claim. Actual historical health, homepage and diagnostics returned HTTP 200.

Direct Git DNS failed again. Feature candidate archive run 51499765877 and the other four queried workflow runs are failed; exact archive job 159155250017 log returned HTTP404 BlobNotFound on this run. Native faster-whisper, PyAV, CTranslate2, yt-dlp and caption client unavailable locally. No new hosted rerun, no native recognition/translation/diarization or fresh installation claim. No gate changed or closed. Version 0.3.0 remains.
