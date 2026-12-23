# 23 December 2026 — bounded contextual subject agreement (isolated trial)

## Actual parent result

Exact parent a183296f135beed16a9c4c6a900cc3757725cdcc, [native run 51330173808](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/51330173808), job 158575060694: dependencies passed, 233 tests and 4 subtests passed; both pinned model preparations succeeded. Six-case evaluator completed, 3 automatic passes, 3 reviews, no errors; strict evaluator exit 1. This is a failed language qualification, not a successful release gate.

Downloaded [artifact 17660997069](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/51330173808/artifacts/17660997069), verified ZIP SHA-256 15fab15083067bb29fbe9fe7d44d53ab2a93da71d9841e496122df7e0b7dec6a and evaluation.json SHA-256 421fa80df5455c81e808eeef452dbdb27bb9eec3704394b79ca694d7dcf43feb. Report binds clean exact parent. Evaluation 14.067 s; time -v wall 14.23 s, peak RSS 568696 KiB (process only).

The paired decode and coverage retry both produced the same correct feminine pronoun within the Anna negation case, joined by a comma. The structural boundary guard still falls back to separately decoded sentences, which introduce an incorrect masculine subject. Long final sentence is preserved, but other material errors remain, including the masculine subject in the next Anna segment and the long correction paragraph.

## Experiment

Keep existing requests, weights, limits, retries, and sentence-wise boundary fallback. Only after both contextual outputs fail the structural screen and agree exactly, consider a single lower-case he/she substitution in the second independent output. Require character-for-character agreement of the entire joined outputs except this pronoun and a comma/semicolon joining boundary. Reject quotation delimiters, newlines, multiple candidate pronouns, disagreements and all other changed words. Keep fallback punctuation and every other character. This is surface agreement, not proof of coreference; both contextual outputs can be wrong. No automatic semantic approval, no corpus/criteria change, no cross-segment fix.

## Local verification

Nine unittest helper controls passed. Exact local helper Git blob 78e59793da74995828e9f665a2e627cbed353a1b; exact local regression blob d787ccb1b65160f3c0fbc153ebc884ee5a2a89cd; fetched published blobs match both.

Reconstructed text from actual captured SentencePiece response token sequences (joined tokens, replaced U+2581 with space, stripped EOS/whitespace; this is not native SentencePiece execution). Replayed extracted exact candidate sentence splitter, structural guard and context batch control flow with recorded request sequence and options. All 24 inference calls in 8 initial batches across 6 cases consumed in original order. Eight sentence-wise fallback pairs inspected; exactly one changed, the first Anna negation segment. Confirmed original actual saved output contained "I said he didn't sell any yesterday." Replay yields "I said she didn't sell any yesterday." The following segment still incorrectly says "Today he can sell one"; the previously omitted final catalogue sentence remains present. No claim of full application execution, exact native detokenization parity, fresh model inference, or fresh-corpus validation.

The inference request sequence/options are unchanged, so no additional expensive native run dispatched just to replay exposed outputs. New helper is isolated on a review branch; package inclusion, full platform tests, native integrated app and broader semantic safety are unverified. Do not promote based on this narrow improvement. PR #2 and master unchanged, version 0.3.0; no gate weakened or closed.
