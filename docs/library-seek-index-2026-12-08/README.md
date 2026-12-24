# Indexed library pagination — 8 December 2026

Parent: 1056bb058e87542bece7229a05b83814778cd7ce. Its four automatic workflows failed before testing.
The three platform jobs returned null steps; Ubuntu job 147450650205
logs returned BlobNotFound 404. Direct git ls-remote still failed DNS.
No manual hosted retry.

The previous corruption-safe sort introduced a full scan and temporary
sort for ordinary library pages. Add an expression index on the exact
existing finite creation-time projection and ID. Keep the existing
creation index and raw records. Split continuation seeks into disjoint
equal-timestamp/ID and older-timestamp index ranges, within one explicit
read snapshot. This also handles arbitrarily many equal or damaged times
without rescanning all earlier pages. Search semantics, limit and cursor
format are unchanged.

Local SQLite 3.46.1: 75 complete parent/candidate traversal comparisons
across UTF-8/UTF-16LE/UTF-16BE, five search terms and five page sizes
matched. Four new maintained pytest cases passed on an extracted local
module: additive migration and raw-row retention across three encodings,
indexed query plans, and interleaved WAL writer between the two seek
ranges (new record excluded from the current snapshot, visible next read).
The extracted candidate list_page and _connect match the published
function fingerprints. The harness uses simplified source fallback;
all tested cached source text was intact. Full application not executed.

Synthetic in-memory 200,000-row library, 50,000 equal-time rows, five-run
median milliseconds (50-item page, no search):
| Page | Parent | Candidate |
|---|---:|---:|
| First | 603.11 | 0.46 |
| Middle of equal-time bucket | 565.20 | 0.32 |
| Older timestamp | 38.27 | 0.49 |
| Damaged timestamp tail | 44.98 | 0.20 |

Page payloads exactly matched. Query planner used indexed SEARCH for
both ranges; index build took 144 ms in this synthetic in-memory fixture.
These timings exclude production connection opening and model workloads;
not a whole-machine or browser benchmark. Index uses additional disk and
write overhead; disk footprint, on-disk migration duration and sparse
full-text search at maximum scale were not measured. Unicode search still
scans candidate rows. No release criteria weakened or closed; version 0.3.0.
