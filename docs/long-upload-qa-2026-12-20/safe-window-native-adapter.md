# Conservative physical-window native adapter and bilingual screen

21 December 2026 (Athens). Verified feature head `45b70c456f2fa63f7c1ff0bb97652eae673a4490`, unchanged draft PR #2. Experimental parent `c561b7705b6f250c854b6749eefb5e19c8e2847a`. Read the acceptance and evidence sections of V1-RELEASE-GATES.md and the last continuation record before work.

## Candidate

The standalone safe-window admission is now wired to a review-only native adapter. Only the exact existing ordinary ASR option set with explicit en/el, no word timestamps, no contextual carryover or VAD, and without speaker alignment/timestamp retry is admitted. Unknown options, continuous nonzero/noisy speech, auto language and other unsupported inputs call the original recognizer once with the identical full PCM object and original options. Each admitted slice uses the same native model and options; the local interval is bounded before restoring its source clock. Text, tokens and speech probability are not filtered or rewritten. Native iterators are closed on exhaustion, early close and late failure; language mismatches fail rather than mixing hypotheses.

The new adapter is not yet a production default. The paired hosted harness calls the actual application recognition function, wrapping only its native transcribe boundary. It reconstructs the exact prior prefix and checks equality of the old and safe planner's 14-window geometry without repeating the already successful prefix inference. Then it uses the existing licensed read-speech fixtures in English and Greek (normal and 20 dB quieter clips), and a deterministic low-amplitude digital-noise derivative of the English source to require exact fallback. Both workers use identical source/PCM, explicit languages, pinned Small model, original decoder options, seed and separate 4-CPU/7.3-GiB/no-swap scopes with 6144 MiB RSS limit. The comparator recomputes word edits and rejects additional errors/deletions/substitutions/insertions, changed noisy fallback, incomplete sample coverage or invalid timestamps. This is exposed development material, not independent natural-conversation validation or a release pass.

## Verification

28 focused local tests passed with the exact new adapter, prior planner and new comparison harness (20 adapter tests, 8 QA tests). They use NumPy and instrumented native iterator doubles, including genuine deterministic PCM noise generation, exact unchanged fallback object, complete sample coverage, clock projection, iterator closure and failure controls; no local model inference or full app execution. Local Git blob fingerprints and published readback:

- asr_safe_windows.py: eff14da0ff76509bfb3ac29e89e67dc736477ae6 (unchanged parent)
- asr_window_recognition.py: 6d476371967a4bc9f14628a546553bd529b6d43a
- tests/test_asr_window_recognition.py: 37a80fed17e05cff46f9488ff442d7ede46e1c67
- tests/qa_asr_safe_native.py: 182d74e51dd9d413151a5ab8c991e06ef7d024e0
- tests/test_asr_safe_native_qa.py: 86907b30712dade53a8cb003f439c1d6cc55bf9f

Direct Git DNS resolution remains unavailable; local Faster Whisper, AV and CTranslate2 are not installed. Five new files published to a fresh isolated review branch with exact sequential expected-parent checks and readback. The production feature SHA remains unchanged. [Native run 50700427375](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/50700427375) at `033b4f1d7ad3adfb0d0cb68e8cd25b98b054a413` has started and dependency installation is in progress; no candidate inference result claimed. The workflow retains exact model/source manifests, actual output and logs. Inspect completed artifacts before deciding promotion. Real spontaneous speech, noisy optimization (rather than unchanged fallback), native speaker/retry, two-hour upload and complete-machine resource limits remain unqualified. No acceptance gate weakened or closed; version remains 0.3.0.
