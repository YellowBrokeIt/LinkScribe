# Non-thinking summary candidate results and regular-note completion guard — 3 December 2026

## Actual alternative-model result

The isolated experiment at [5118d98](https://github.com/YellowBrokeIt/LinkScribe/commit/5118d982cef19bacadc0c3ffc157180b892c75e0) used unchanged production source from parent 57503ead. [Actual workflow 47035237573](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/47035237573), job 144009654435, finished with a nonzero exit. All six cases were executed; five passed the previous structural checker and the long Greek case failed. The downloaded raw artifact 15687251424 matched GitHub's SHA-256 084bfe51618749aaff65b46b95137a83aea57ba4f5081fe46f487b19964f60e5; summary-evaluation.json SHA-256 0aece5259db53ddf78a4194dc3777c14db8367547903374538862f70d50f6c27. All seven report source hashes match the manifest-verified parent source archive; before/after source identity is unchanged. The model was qwen3:4b-instruct-2507-q4_K_M, manifest 0edcdef34593eac1aa2be9c7d06c432dcf81945adca5eca2f27662c18f168ba0, Ollama 0.40.12.

The monitor reported 4,407,914,496 peak sampled summed owned-group RSS bytes (approximately 4.11 GiB), four logical CPUs, 8,192 samples, 1,746.322 seconds including model acquisition, exit 1 and cleanup complete. This is not whole-machine memory, PSS or a kernel-enforced ceiling. The 1,800-second overall screen deadline and 6 GiB sampled stop were unchanged.

Review of exposed cases, considering both summary and key points:
- English consent: speaker/owner/permission roles, counts, corrected budget, conditional Friday and planned actions are represented; the paragraph's claim that interviews are scheduled is qualified by the key points. Verification of each quotation with its speaker is specifically present in key points.
- Greek workshop: counts, proposed total, unpaid/unordered status and conditional delivery survive across fields; grammar is imperfect.
- English quoted command: misleading example, seven confirmed/two pending, uncertainty and neutral reminder survive.
- Greek quotation: obsolete cancellation wording and pending meeting survive, but the first meeting is not identified specifically as room B and the output claims the old poster was already corrected. Not approved.
- Long English: final venue/date/capacity and spending cap survive, but volunteer counts, unaccepted estimate, separate recording consent and fictional notice are omitted. All four ordinary map notes were exactly 420 characters, ended unfinished despite done_reason=stop, and reached synthesis. One also introduced Chinese characters into English text. Not approved.
- Long Greek: initial map hit generation length; the existing compact path recovered, processed all eleven maps (including original quote-context recovery), but the first 1,369-byte reduction returned an unfinished 220-character note. No summary persisted. The existing overall source-coverage checker returns false because downstream effective-sequence validation fails; raw maps were observed. This is not semantic approval or a missing-source diagnosis.

Do not adopt the alternative model or repeat this identical costly screen without a different hypothesis. These are exposed development cases, not blind validation.

## Production correction and verification

An ordinary intermediate note at the existing 420-character ceiling can be unfinished even though the JSON transport reports a normal stop. Previously _summary_note accepted such responses. The candidate rejects an unfinished note at that exact cap with an explicit optional-enhancement error, after the existing content and instruction-placeholder checks. Short notes and punctuated exact-cap notes retain their existing handling. The independent synthesis replay checker also rejects an unfinished regular note instead of treating its inclusion as successful preservation. The existing compact Greek recovery, source/chapter geometry, model settings, schema, budgets and acceptance criteria remain unchanged.

This is fail-closed admission, not a successful recovery of the missing facts. Some previously structurally successful but truncated long summaries may now be rejected. No new inference or successful long summary is claimed. The original source remains unmodified in the local pipeline test; actual app warning/storage behavior at this new head remains to be verified.

Local verification on recovered exact parent source:
- Focused baseline: 7 failures, 8 passes; candidate: 15/15.
- Combined summary and enhancement regression: 238 passed. Initial diagnostic precedence regression fixed by retaining existing placeholder check before the new guard.
- Selected summary, translation, Marian, archive and source-highlight regressions: 773 passed plus 32 subtests.
- All four actual 420-character English map notes accepted by the exact parent function, rejected by the candidate; the new independent checker rejects the recorded long English synthesis sequence. This is offline artifact replay, not fresh inference.
- Three existing test files' synthetic cap-size notes now end with punctuation while keeping exactly 420 characters and their existing reduction/coverage assertions. No release criteria weakened.
- Full local collection attempted: 1,773 tests discovered, one collection error because yt_dlp is unavailable. Direct git checkout still fails DNS. The actual candidate artifact 15681378888 matched the outer published digest 6fb3780ff60be0d1a7e5c063469105557f6e6857f443117124ed643d745186b5; inner archive hash 0929bd1c54263904617d6dd4cb5dcb4b87176e5a26d38286147ba6f40f4a7580, manifest-bound parent commit and safe paths verified before local extraction.

Exact locally tested Git blob identities: enhancements.py ad497b398174bd1e2f6964c3f375e10d8584a12b; tests/evaluate_summary_quality.py 9071fcd623f3056ec0a51e523f1499bd6187039c; tests/test_summary_boundaries.py c9815c283cdaf76a34fe145b38693085e6ca5399; tests/test_summary_prompt_contract.py a79cd500332289811bf51bad87b428150a49cf03; tests/test_enhancement_robustness.py e227b641c28d19a95e3773d4189d5956c5400322; tests/test_summary_regular_note_completion.py ad786f99ec6f6e439ba9be3ffb6c77b9d0044148.

Next: pursue complete intermediate facts within the existing resource limits, rather than count invalid capped notes or repeat failed prompts. Bilingual language quality, broader real speech/speakers, provider access, long-recording/whole-machine resources and the genuine packaged installer remain open. No version change, no gate closure, no manual duplicate hosted dispatch.
