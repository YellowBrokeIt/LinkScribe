# Greek keyboard search — 14 December 2026

Exact development parent 34f43b5ead4df77833d829f4f776b4080f28bba1. Version 0.3.0, draft PR #2. No release criteria weakened or closed.

## Actual latest hosted results

Exact-parent [platform tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49197869020), [PR tests](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49197875117), [browser](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49197869034) and [candidate archive](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49197869007) passed. [Independent QA](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49197869064) failed three native AI jobs; Python 3.11/3.13 API, real upload and fresh Linux installation passed. Recovered actual artifacts 16712110904 (summary), 16712559405 (long Greek summary) and 16712480170 (translation). Summary structural 4/6: direct quotation/correction exceeded the 644-character limit at 170.581 s; long Greek failed at 1153.381 s, final synthesis timing out at 240 s. Long English structurally passed. Translation nine automatic passes, two review flags, one error; long English-to-Greek archive failed on the interview/letter substitution after the sole recovery had been used for an earlier clipped output. The native outputs contain meaning/grammar errors; no quality approval or claim that transport caused them.

## Implemented

A real local SQLite reproduction showed that an ordinary Greek keyboard query without tonos, such as ΑΘΗΝΑ, failed to find saved Αθήνα. This also affected the latest actual QA's unchanged Greek transcript source. Unaccented modern Greek queries now additionally find accented words in titles and source text. Explicitly accented queries remain exact (πότε/ποτέ remain distinct when typed with accents); diaeresis, Latin accents, literal punctuation, normalization, paging and original text remain intact. Mixed queries with an explicit Greek tonos retain the existing exact behavior; this is not fuzzy, transliterated, or general polytonic Greek search. No schema migration, source edits, model calls, index rebuild, or backend change. README documents the behavior.

## Local verification

Direct git DNS failed. Exact source archive artifact 16711347074 recovered; manifest binds parent and inner ZIP SHA256 db6d32c745f9c4fa3588bea395931895eaff00e93910d9996770adff4fd4f165. Parent library.py Git blob 21077c09a4a2a7fa1239b9e81a55cb8bac608f79 and README.md blob b3e12fe3be7a1316711fafccd057a27b05079846 matched GitHub.

New tests: parent 39/56, candidate 56/56; 81 combined with previous Unicode and damaged-cache tests; broader maintained local library/backup selection not importing app: 544/544 in 9.92 s. Actual SQLite UTF-8/UTF-16le/UTF-16be databases, equal-time cursor traversal, exact accents and literal punctuation, source/cache preservation, damaged-cache fallback, and validated ZIP backup/restore of the owned Greek quotation/correction fixture (identical full saved record) tested. Local synthetic 1,000-row/3.42-million-character search scan, five runs each: median 194.8 ms explicitly accented query and 420.1 ms unaccented query; all three expected rows returned. This is a bounded local search measurement, not full application resource qualification. Additional folding adds scan cost; no performance claim for large real libraries. Full HTTP/browser and native media/model execution not repeated locally. No redundant hosted retry.

Tested blobs: library.py 6d1dd1fb663fe944199c62af0be18d9435615d43; README.md b2660bc3bb1b64565aa100ad1e90c5c443cef4b1; tests/test_library_greek_tonos_search.py a46a2d31b935b8274734ffe84df4e899478fdb23. Native AI accuracy and live provider restrictions remain independent blockers. No stable branch change.
