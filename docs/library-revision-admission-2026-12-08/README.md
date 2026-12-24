# Library revision admission — 8 December 2026

Parent: `cfe372047e80a2f46563679d152312de97c26a7b`. Draft PR #2. The release gate document was read at this exact parent (blob b32d941725ec527e030baf0276b585168cb8ce22).

## Reproduction and correction

The persisted revision is used as an optimistic-lock token by rename/edit, source highlights and processing-warning writes. SQLite REAL affinity can contain negative values, infinities, nonnumeric TEXT and BLOBs. The old helper could silently replace negative or negative-infinite stored tokens, and raised a TypeError instead of a controlled conflict on TEXT/BLOB. A nonfinite or negative wall clock also needs explicit rejection before revision allocation.

The new helper rejects invalid persisted tokens and invalid current clock values before allocation, retains valid monotonic nextafter behavior, and rejects exhaustion at the largest finite float. No database migration or data repair occurs.

## Verification

A native SQLite in-memory transaction replay using the exact extracted old and new helper (Python 3.13.5) exercised ten stored values across five clock conditions, plus maximum finite exhaustion. Parent 26/51; candidate 51/51. The replay updates a title and revision only after allocation; expected rejection checks the complete original row. Extracted parent helper SHA-256 6ca454444384846b75a6c5241814185abe8380795af07c3cb3e2a1d0b41203da; candidate e8840767874913ca3d2be986992aae94a662f762328c5dee5419e5bb4d4d0280 (both including trailing newline). This is not a full application test. Added maintained tests exercising SQLite affinity, maximum finite value and four actual library mutation paths; those full-module tests have not executed locally.

## Unresolved

Exact parent four hosted workflows failed before any test steps: 48038940360, 48038940364, 48038940418, 48038940421. Platform jobs have null steps; Ubuntu job 147382863513 logs returned BlobNotFound 404. Direct local clone still fails DNS. No manual hosted retry. Read-side timestamp damage, malformed native TEXT decoding before the allocator, whole-app verification, language and provider quality remain open. No default, release gate, stable branch or version change.
