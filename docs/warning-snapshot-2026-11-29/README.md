# Consistent saved-warning reads — 2026-11-29

Parent: c358a842e1cfb0ab1ec150f13beda72c3ebb74c0; draft PR #2. Read V1-RELEASE-GATES.md and the Marian cache metadata recovery evidence. Parent hosted PR workflow [46246645900](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46246645900) completed successfully.

Batch history may request up to 1,000 saved warning records. The warning lookup issues chunks of 500 without a read transaction, allowing a writer to change or delete rows between chunks. A deterministic interleaving of two real SQLite WAL connections with 501 requested identifiers reproduces both inconsistent update and deletion results. The fix begins a read transaction before any chunk, preserving a single snapshot for this lookup. Existing connection closure releases it even on exceptions. This does not claim an atomic snapshot across separate batch-store and library calls.

Local Python 3.13.5 / SQLite 3.46.1: 2 failed in 0.22s before; 2 passed in 0.05s after. Both cases confirm subsequent reads see the new state, duplicate/empty IDs do not add queries, the reader is closed and original Greek warnings remain intact for the in-flight snapshot. Tests use a real database and a deterministic connection proxy to commit between queries, no simulated SQL results. Local isolated module contains the exact repository _connect and warning functions, with standard-library imports only; the rest of the application was not run locally.

Git blob identities for the tested _connect section d48af0cf2fddc6524063f54523e20c80750f1d2f; original warning function 40930dcbd4dde6c541786d4ad9f293e47dacdb0e; corrected function 39f975d7e4f418718ec528dc58c4a969507fbb38; test 21fc4b68bf3d1cf5c5802524773325576ebc3087; full updated library 9ac7c731f111aba4268092af84e3450ba82e3522. Section and test hashes matched before publication.

Hosted full-suite verification of this checkpoint is pending. No model inference, provider access, whole-machine resource or generated-language quality is established. Release gates and 0.3.0 remain unchanged.
