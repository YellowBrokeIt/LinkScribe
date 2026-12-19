# Bounded sentence framing after a spent translation retry — 14 December 2026

Exact parent 09963308e588b4c5f524c072d8be592eb58f5274; draft PR #2. Direct Git DNS failed; source recovered from exact-head candidate artifact 16730481618. Manifest and inner ZIP SHA-256 0b43b2d8dc8419bd651d734d80caead076877d19536ce0eb79c1b9250cd6faca verified. Parent enhancements.py Git blob 696673ccfc63d400c3bc5477dd626c26ca119137 matched GitHub.

## Actual failure and alternate processing

Independent QA run 49243891392 completed the 12 translation cases, 9 automatic passes, 2 review flags, 1 execution error. Artifact 16731473033, extracted translation-evaluation.json SHA-256 90d87f8a12f1541f08dadf6d9ceb9d863f9034403257637cf4e31f649b124cb4. Long EN-to-EL archive case failed after 339.215 s: the second paragraph had already consumed the sole retry after a truncated response; the fourth paragraph then changed an interview being released into a letter, despite both terminology instructions. The application correctly rejected it. The five actual inference replies are retained in tests/fixtures/spent_interview_actual_replies.json, with source and reference in the existing corpus.

Rather than add another request or another noun substitution, the candidate gives each of the consecutive sentences of an eligible dense English publication paragraph its own JSON response position in the existing request, with full paragraph context still available. Only after the shared retry has already been spent, only one whole dense paragraph per request, and only one explicit interview-publication sentence with no competing objects, numbers, opaque references or ambiguous boundaries. Existing safe declarative splitting is reused; prior duration-retry behavior is retained. The original byte and item limits, model, timeout, token and one-retry budgets remain unchanged. Validate every sentence, the grouped result and the rejoined paragraph before the ordinary checks; retain exact separators and transcript metadata. Malformed array cardinality, copied text, wrong interview object and empty replies fail closed. No direct replacement of Greek words or rewriting the original transcript.

## Local verification and limitations

19/19 new tests passed; the old implementation fails the alternate-framing and separator behavior checks, and lacks the new routing helper (13 failures overall, 6 passes; 11 failures are missing helper, not separate defects). 71 focused combined tests passed in 0.99 s. All maintained test_translation*.py modules: 1,100 passed in 8.99 s. The actual first four inference replies were replayed with the final four reference sentences as a synthetic alternative, not a fresh native translation. Earlier native replies contain grammatical/meaning errors even when accepted by structural guards. Full long case and fresh native quality remain unverified. No full local application test claim.

Tested Git blobs:
- enhancements.py 718517ab2244bcf0e7b996c0d096e442c0b67851
- tests/test_translation_spent_interview_sentences.py 78ef9ba015f40c89a65c748b81fe3434f9f2eac8
- tests/fixtures/spent_interview_actual_replies.json eaa78631ed6981386df33a6f4df11b970e0c308e

## Exact-parent actual hosted results

Platform [49243891435](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49243891435), browser [49243891403](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49243891403), candidate ZIP [49243891465](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49243891465) passed. Independent QA API Python 3.11/3.13, fresh Linux and real audio upload passed. Summary short shard passed, long Greek shard failed at final synthesis deadline 240.001 s (1109.137 s total; 21 inference requests), original transcript and exports preserved; artifact 16732961305, extracted report SHA-256 3fd16382996b972538335ba51d434cf4bb586bc7d498e97714abb86d2fc16113. No semantic approval.

Live-source [49243891426](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49243891426) failed overall. Dailymotion individual and mixed batch with actual YouTube sign-in failure, restart with two retained records and exports, silence and noise passed. Three of four strict late-dialogue anchors passed: the words "The world's changed Celia." are present but the single-record segment spans 511.96–535.28 s, outside the unchanged permitted 510–529 s window. Mixed batch retained the same phrase at 518.28–520.28 s; do not substitute that result for the individual anchor or relax the checker. Artifact 16730003431, extracted tail report SHA-256 5acabf673d7b07e743ab3f6bc1350d6583ef32558b35bd51ab285ebc7dd53380. Broader provider availability, timing and speech quality remain open; no login bypass.

No manual hosted dispatch or acceptance gate change. Version 0.3.0; fresh candidate native inference, whole-machine resource qualification and remaining release gates are open.
