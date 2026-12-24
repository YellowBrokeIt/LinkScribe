# Greek compact final synthesis budget — 2026-12-05

Parent: b8b32f103f5c57732e43de6015ec56354e85f050. Branch feature/linkscribe-v03-reliability; draft PR #2. Release gates unchanged. Version remains 0.3.0.

## Exact-parent verification and failure diagnosis

- [Independent QA 47427271571](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47427271571): fresh Linux installation, API Python 3.11 and 3.13, real upload/PyAV/Whisper/SQLite/export and translation execution passed; summary failed.
- [Platform](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47427271705), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47427271544), [candidate artifact/install](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47427271527) passed. PR platform run 47427281254 passed.
- Actual translation: 12/12 completed, 7 automatic passes, 5 review, zero execution errors. Meaning remains unapproved.
- Actual summary: 5/6 structural passes. Long English 186.56 s, short Greek 172.976 and 189.082 s, long Greek failed after 909.518 s.
- [Summary job](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47427271571/job/145371677725) and retained summary artifact 15892788676: final Greek synthesis consumed its 240.101 s deadline. Daemon log showed 2528 prompt tokens, 2048 processed at 54.44 s, last logged n_gen=1032 around 6.22 tokens/s averaged. HTTP 500 followed cancellation; unload acknowledged. No usable partial final JSON or demonstrated OOM. Eleven source chunks, twelve maps including one recovery, two reductions, one synthesis and eight unloads. The final user message was 2958 UTF-8 bytes; the original closing excerpt (865 bytes) would exceed the 3200-byte limit. Intermediate selection and reduction already lost factual conditions. This is not a semantic-quality pass.
- Source archive recovered from candidate artifact 15890588118 after direct Git DNS failure; outer SHA256 f80aeef53c85be25d43162199f7c274f57219cc8ce89fcbb2e4520bd43fa0bab, inner SHA256 370ea62b442544fc0e99c7f36836c842f812f25d5d7784e30b7483e4e1ebaffd. Manifest head and parent Git blob identities checked.
- Summary artifact ZIP SHA256 5791e5c27afd6eb2d977839ed61769533d8623b4333feb4b4837045b82929149; report SHA256 a126eeb753c29f036b522160ac08fc6bd00d2c3338843552424ea2b427eb857f. Translation artifact 15893137103 ZIP SHA256 5e6afbf0995b525e8d685ee483b41aaa4804479332bd42b2eee884c57f0d6db9.

## Implementation

Only long Greek summaries that have entered compact recovery receive a shorter native final prompt (35–45 words summary and 8–14 per point as soft targets) and a bounded sentence schema: 420 characters for summary, 160 per point, maximum eight points. Reject truncated, cap-saturated, malformed, incomplete or multiline responses instead of silently trimming. Independent QA checks the actual final request and response contract. Preserve source, public summary/points/chapters fields, all deadlines, model, input budget, token budget, recovery count, speaker/closing-source grounding and other language paths. The old synthetic fixture that returned multiline notes verbatim now returns a complete marker sentence; its marker coverage assertions remain.

## Local verification

New regression controls: parent 2 passed/15 failed; candidate 17/17 passed. Existing focused Greek and contract tests: 80 passed. Selected suite:

    python -m pytest -q tests/test_*translation*.py tests/test_*summary*.py tests/test_greek_compact_synthesis.py tests/test_spent_retry*.py tests/test_isolated_*.py

925 passed in 5.91 s. Full app/native inference not run locally; PyAV, yt_dlp and Ollama/model unavailable.

Offline replay of all six cases against captured actual transports from the retained summary artifact: parent 43/43 requests exact including controls; candidate 42/43 exact, only long Greek final system prompt and schema changed. Same final user message (2958 bytes), same timeouts and generation limits; system prompt 2303 to 1883 UTF-8 bytes. Successful five case outputs identical, actual final timeout re-raised and cleanup matched. Independent source and synthesis preservation checks passed. This is not new inference.

Tested Git blob identities:
- enhancements.py: 4c54d4357be73ad0a33b7ca6517022e7cf033cd7
- tests/evaluate_summary_quality.py: 3f84045bf93ba59670cfea9ba4adf6d801b4c58e
- tests/test_greek_summary_length_recovery.py: 2eb3d2c9579c0eefe1e642c17bb4fa6ca9ec9ebd
- tests/test_greek_compact_synthesis.py: da97d85eb8590cb705ad56bdd88443675123274f

## Limitations and continuation

The narrower generation envelope is an engineering choice, not a release-gate change. It could reject legitimate lengthy or nuanced summaries and may not fix inference latency; native Ollama schema behavior and actual coverage must be verified. No language-quality or resource gate is closed. Source fact loss in earlier map/reduction stages is still a blocker. Continue with actual candidate QA and improve source-grounded completeness, translation meaning, permitted providers, acoustic quality and measured resource limits. No redundant manual hosted dispatch.
