# Strict browser backup Unicode conflict — 2 December 2026

Exact parent `9ffba3169b1e1dde4715e852bfe7bfe36e720bc2`, draft PR #2. The exact-parent [platform workflow 46860893383](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/46860893383) returned completed/success.

A damaged SQLite TEXT field could cause the driver's implicit UTF-8 conversion to raise OperationalError during iteration, before the backup's per-record consistency handling. The browser received an internal error rather than the existing HTTP 409 with instructions to preserve the database. The dedicated backup connection now uses a strict UTF-8 text factory, classifying only UnicodeDecodeError as BackupInconsistent. No substitution, row omission, partial download, schema change or write is permitted. Genuine unrelated SQLite failures still propagate. This change addresses invalid UTF-8 returned by SQLite, not every possible storage corruption (including invalid UTF-16 that SQLite itself may normalize before returning text).

## Verification

Direct Git checkout still fails DNS (exit 128). Local exact-function adapter replay on actual SQLite databases and FastAPI HTTP/ZIP responses: 10 failed, 4 passed on the parent (each corrupted column raised actual sqlite3.OperationalError); 14 passed on the candidate. Ten corrupt TEXT columns in a second record each produce HTTP 409, no attachment, closed temporary stream and unchanged raw rows. Healthy English/Greek/emoji data, speaker label, translation, chapter and provenance export on UTF-8/UTF-16LE/UTF-16BE databases; an actual SQL authorizer denial still raises DatabaseError. Local harness uses exact backup writer, row/JSON/timestamp validators, HTTP route and streaming response; small library connection and metadata adapters, no non-null valid highlights fixture. No full application import/startup, actual restore or browser interaction was executed for this checkpoint. The regression file is identical to the one run locally and will run against full repository modules in CI.

FNV-1a Unicode-codepoint fingerprints: writer/read block parent df1bb15a, candidate 458bc578; regression file b0c98c58. SHA-256 of candidate block 20d743330d45865d871aed2c8ec9f6e6eaed8438368eff4db2ccad6193aacc67; regression file d28751dc0a85345b0692280dfee5a69087eaeba247722f4bf25d200b7534a798.

No redundant hosted AI workflow manually dispatched. Exact-head full integration and prior release blockers (semantic language quality, live providers, broad speaker recognition, resource fit) remain open. No release criteria weakened.
