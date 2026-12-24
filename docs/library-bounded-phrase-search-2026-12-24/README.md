# Bounded transcript phrase search — 24 December 2026

Exact parent c0a9e1f2eb619587ead26a2147d605e9c1b5898d; draft head c7d4f84478a0a70a7ed22924048cf0a30544b9f7; prior continuation #8039292087. Parent 15 commits ahead, zero behind draft.

Measured a performance regression in the previous whitespace-flexible search: a 191-character valid query containing repeated words and an absent final word repeatedly scans each possible position. The API accepts up to 200 characters. Replace the unanchored multiword regex with literal search over 65,536-character whitespace-normalized windows, merging whitespace runs and retaining term-length-minus-one overlap. Exact and explicit-whitespace paths, punctuation, Unicode/Greek folding, stored records, title search, previews and translation boundaries unchanged.

Real local SQLite callback on a one-million-character body (500,000 repetitions of a followed by a tab); three uninstrumented calls per version. Parent seconds 0.9542, 0.9302, 0.8527 (median 0.9302); candidate 0.0735, 0.0662, 0.0618 (median 0.0662), about 14x faster on this input. Both returned zero matches. Separate tracemalloc peaks 2,006,988 and 2,825,595 Python bytes respectively: additional bounded window allocation, not an RSS or whole-machine measurement. No universal speed claim.

45 new local equivalence controls (35 real SQLite Greek window-boundary cases; multi-window whitespace, positives/negatives, literal and 150 seeded comparisons) and 40 exact prior controls: 85/85 parent and candidate. Exact extracted production search section Git blob hashes ada86a9f332fa78f770c7c40b659048d605bca23 (parent), 6340274f2f13de2a65751da8cbea2a0e190d5f47 (candidate); new test blob 9748d972a5f2be4e6c83d7dc2292d4308c64151a, prior test c1f70862b8a3c3e90ae3b063617643ded2c5a131. These are isolated production-helper tests, not the full application or browser.

Direct Git DNS unavailable; AV/Faster Whisper/yt-dlp absent. Four exact draft push runs remain failed (51499765913, 51499765877, 51499765900, 51499765927). Actual Ubuntu job log 159211952554 again returned BlobNotFound/404. GitHub public status reports Actions operational on 24 December; repository-specific recovery unverified. No redundant hosted retry.

Version 0.3.0; no acceptance requirement weakened or gate closed. Full integrated application, native inference, provider access, semantic/speaker accuracy and whole-machine qualification remain open.
