# Storage-action contrast and Greek reduction priorities — 2026-12-05

Parent: ba4c324e12d3d092494a67810a003edb3d08a015, feature/linkscribe-v03-reliability, draft PR #2. Version 0.3.0.

## Exact parent evidence

Push workflows 47461892210 (platform), 47461892222 (browser) and 47461892287 (candidate archive/install) succeeded. Independent QA 47461892233 passed API Python 3.11/3.13, fresh Linux install, actual speech upload and translation execution; summary job 145489663801 failed. Translation artifact 15907279225 completed 12 cases (8 automatic passes, 4 reviews, zero errors). In the automatic-pass terminology case the original recording noun was now recognizable, but both occurrences of “saved” became finite transcription verbs: “Maria απομαγνητοφώνησε το κείμενο ως αρχικό αρχείο κειμένου; δεν απομαγνητοφώνησε την αρχική ηχογράφηση.” That is a different action; it is not semantic approval.

Summary artifact 15909490667: 5/6 structural passes, long Greek timed out after 1169.127 seconds overall, with transcript retained and a warning. Final request 3196 source bytes, 1883 system bytes. Server log records 2440 prompt tokens, 2048 prompt tokens processed in 91.79s, and 718 generated tokens at about 6 tokens/s before the 240s timeout. Prompt processing and generation both contribute; neither memory exhaustion nor repetition of an unseen final response is established. Actual compact reduction inputs 1105 and 684 bytes (SHA256 e605f4336c4e8c7e9ff8c4fdddbcec7ce0e9f9e880ba43fc2f80be829a1d8e4f and a0422530724fc758ba78567d46aa96e21a2605cddf0d73627dcd25acffb76934). First reduction discarded the approved EUR215 limit while selecting introductory and contact details; second spent both facts on accessibility and omitted two confirmed versus three interested volunteers. Final synthesis therefore lacked those exact selected facts.

Source candidate artifact 15907282807 outer SHA256 703b2f37e6bf5ce1f515980fffcf8bfae4758f9f5c8e99a369dbe4fa02fa43eb, inner ZIP da9431947cf4c35154dbadfc71cc33e313983f47bfb73c8022e94e561338ffe6, manifest exact parent. Direct git unavailable (DNS failure). Translation artifact ZIP SHA256 ecccdc5b5a5eebb66a00e5d066a050fe51a7047cab8fdf62a4753959da420f56; evaluation SHA256 035428116e8b835bbf87b727c4bab67a6c26522ddf588dd70782f3981ad3ec5d. Summary artifact ZIP SHA256 f4e505a2762ab55e181a5905d1db7a28ffba7389ea8bf164e21fb94b133ef9c8; evaluation SHA256 34629dc91ad3a3fbe8d83a2c650cf241fea32a7e591152774586b768cdb3ec4b; server log SHA256 79670c577a4f2e467eb8a8a62a120800294992523bf41507c3c3f710ea13883a.

## Candidate

Add segment-local bilingual storage-action guidance only for explicit original-recording/written-transcript contrast with storage and no detected transcription verb. Reject a positive finite transcription verb with no storage action in the result. Do not confuse the written-result participle with an action, or reject explicit mixed transcription and storage. Original transcript remains intact, no automatic rewriting or additional inference.

Compact Greek reducer prompt now explicitly prioritizes decisions, limits and numerical distinctions over introductory material, requests different facts per item, and asks to keep quantity, unit, object and status. Original quoted-error, attribution and chronological constraints retained. Independent observer pins the new prompt. This is guidance only, not a numeric coverage guarantee. The prompt grows from 1180 to 1402 UTF-8 bytes; no request payload source, schema, deadline, token/context cap or retry allowance changes. A longer prompt may increase latency.

## Local verification

Focused files: parent 28/32; candidate 32/32 (new storage controls and strengthened prior exact-input replay). Selected suite 968 passed, 4.03s:
python -m pytest -q tests/test_*translation*.py tests/test_*summary*.py tests/test_greek_compact_synthesis.py tests/test_spent_retry*.py tests/test_isolated_*.py --disable-warnings

Offline replay of all six actual parent summary cases: 43/43 exact events at parent; candidate 41/43 exact, only two reduction system messages changed; all five saved summaries reproduced and long Greek timeout reproduced. No fresh model call. Exact retained translation error now rejected in focused test; reverse and corrected responses are synthetic. No full local suite or inference pass claimed (yt_dlp, faster_whisper and PyAV missing locally).

Tested blob identities: enhancements.py feb30c3dc65879a3f0bd878daae1f0aa1d5ad867; tests/evaluate_summary_quality.py 1a9c8b1f4e6c825da9ba23a321fcfb1413e86a15; tests/test_translation_original_recording.py abedf5ceeef38dc8986b227b7c17cb9cc63bbae6; tests/test_greek_summary_source_qualifications.py 15227c65e8f997bd0fe842f21f13605dbbd3ed8e. Gate file b32d941725ec527e030baf0276b585168cb8ce22 unchanged.

## Limitations and continuation

The storage guard is conservative: it cannot infer all paraphrased actions, mixed actions, missing nouns or changed negation. It can reject unusual legitimate paraphrases and makes unresolved substitution an explicit translation failure. Greek priority guidance cannot guarantee factual retention; both final synthesis latency and source-map/reduction fidelity remain open. Next review actual new artifacts before further prompt tuning; consider bounded source-evidence retention or an independently benchmarked permitted model rather than repeatedly relaxing acceptance. Wider provider, acoustic and whole-machine resource gates remain open. No manual hosted rerun, release or gate closure.
