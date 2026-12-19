# Library timestamp read isolation — 8 December 2026

Parent: 2da9b17a5b8ef15f3298b3d70b0f4291c398c9b3. Its four automatic workflows failed before testing; all three
unit/API jobs had null steps. Ubuntu logs request returned BlobNotFound 404.
A fresh direct git ls-remote failed DNS resolution. No hosted retry dispatched.

The parent returned invalid numeric values or failed decoding malformed TEXT
timestamps in library pages. Nonfinite values cannot be serialized as strict
JSON; damaged creation times also corrupt the seek cursor. This candidate
projects only admissible native numeric timestamps; invalid values are null
in read responses. A reserved -1 seek key orders damaged creation dates after
valid dates, retaining their IDs and searchable source. The UI explicitly
labels an unreadable creation date. Individual reads retain source and add a
warning. Mutation selection projects damaged revisions to null so the existing
allocator rejects them before a write rather than raising a SQLite decoding
error. Strict raw backup reading is unchanged.

Local isolated native SQLite replay, three database encodings, seven damage
values, two fields, two searches and three page sizes: parent 0/252,
candidate 252/252. Revision projection/allocator replay: parent 18/21,
candidate 21/21. Raw rows checked unchanged; valid maximum finite timestamp
and normal ordering checked separately. Extracted list_page and timestamp
helper matched source text fingerprints; simplified source fallback in the
harness (all fixtures have intact cached text). Node checked the null date
label expression, not a browser session. New maintained full-module tests
added but not executed here. Detail-read warning wiring and mutation
integration are not full-app verified. Expression sorting may require a
temporary sort rather than using the existing creation index; large-library
performance has not been measured. No AI, provider, release, resource or backup
acceptance gate changed or closed. Version remains 0.3.0.
