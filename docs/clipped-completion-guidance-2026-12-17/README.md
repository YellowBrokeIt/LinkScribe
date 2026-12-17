# Clipped translation retry — 2026-12-17

## Source and verification

All five push workflows for 199be79e40ff51def4f63c749930416202900d74 completed. Cross-platform, browser and archive passed; independent QA 50009322429 passed both Python suites, fresh install, actual file upload and both native summary jobs plus combined structural coverage. Actual default Ollama translation job 154155780162 failed with 9 automatic passes, 2 review flags and 1 error; 12/12 cases executed. No automatic result is semantic approval. Live provider workflow 50009322452 failed overall; no provider policy was bypassed.

Feature fast-forwarded with expected head 199be79e40ff51def4f63c749930416202900d74 to 00f7cfe8a8f120746f9a42edc35c8d78cd770716 after confirming all parent push runs completed, one-commit ancestry and exact three-file scope. Previously tested static/index.html and tests/test_saved_edit_reopen.py blobs matched evidence.

Recovered actual candidate artifact 17094887988, outer SHA-256 4efe65005e7412a4f0531de190aca166f23ef64ca65daf36fabf477e45c67b67, inner source archive SHA-256 463debb51bd005563eca3e372953cc89ad5cb349b811bcea346b3b89db3fcd9d matches manifest. The modified production and test files are unchanged between that archive and 00f7cfe.

## Actual failure

Downloaded translation artifact 17096291225 (ZIP SHA-256 ce4a482ad45a75c7dd04a862d1f52d42b039471808a8e011a69bdf87564ad02c). The previous color-guidance case now passed automatic checks on the first request (39.204 seconds total); the actual Greek still contains malformed folder spelling and punctuation, so semantic quality is not certified. The long English-to-Greek archive failed after 187.184 seconds: the initial reply clipped a paragraph after a partial word and editorial comment; the only recovery introduced a decision to bring microphones rather than the completed act of bringing them. The existing final guard correctly rejected the translation; original source unchanged. Both replies and exact source for that paragraph match ACTION_INITIAL/ACTION_SAVED/ACTION_SOURCE in tests/test_translation_action_object_conflicts.py.

The retry previously warned against completed-action drift only when the first reply exhibited that specific failure. An editorial clip can hide it until the sole recovery. The candidate reuses the existing past-action source pattern on editorial-clip recovery in English-to-Greek to include the existing warning. It changes no initial prompt, request count, decoding settings, result validation, source text, model, provider or release criteria.

## Local verification

From reconstructed source, PYTHONPATH=. pytest -q tests/test_translation_action_object_conflicts.py --disable-warnings on parent plus new tests: 2 failed, 26 passed (missing retry hint). Candidate combined with test_translation_spent_interview_sentences.py and test_translation_spent_plain_paragraph.py: 68 passed in 1.02s. Candidate PYTHONPATH=. pytest -q tests/test_translation*.py tests/test_color_retry_lexicon.py tests/test_long_translation_paragraph_entries.py --disable-warnings: 1383 passed in 15.45s. Actual failed outputs remain rejected; successful corrected output and unrelated negative control are synthetic. New guidance does not establish semantic improvement; exact model execution is required.

Tested blobs: enhancements.py 8fcecf06ea466d13e6318990d2d0e4f0f4c80c93; tests/test_translation_action_object_conflicts.py 37e9e511223480fe786c038e13a10ed5811b57a9. Published on isolated review branch with exact-head checks before sequential writes; no further feature update while fresh hosted jobs run. Direct Git DNS unavailable; no local Ollama. Speaker quality, semantic quality, live provider access and whole-machine resource qualification remain unresolved. No release or gate closure.
