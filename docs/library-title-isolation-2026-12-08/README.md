# Damaged library-title isolation — 2026-12-08

Parent: 4d5da8077d6e1ff1ef3a693733af502c51541bb8, feature/linkscribe-v03-reliability, draft PR #2. Version remains 0.3.0.

While the isolated EuroLLM workflow 48009218353 remains blocked before runner assignment (no steps or execution logs), investigated a separate library reliability issue. On a real local SQLite database a malformed mandatory title caused the entire library listing to fail with OperationalError (invalid TEXT) or returned raw bytes (invalid BLOB); searching healthy peers was also at risk. Healthy title controls passed.

Candidate changes the listing projection and search predicate to decode titles strictly using the database's native encoding, not the derived-cache BLOB convention. A damaged title is visibly unavailable in the listing, does not match the placeholder in search, and its intact transcript preview and healthy peers remain discoverable. Opening a damaged-title record now raises the existing UnreadableTranscript conflict class with a title-specific message rather than returning invalid title bytes. It does not repair or overwrite the title; strict backup admission remains unchanged. This is intentionally a fail-closed read path, not recovery of damaged metadata or a general solution for other corrupt mandatory fields.

Local Python/SQLite isolated SQL probe: parent 3/9, candidate 9/9 across healthy, malformed TEXT and BLOB cases in UTF-8/UTF-16le/UTF-16be databases. Actual local database checks covered listing, title/content search, paging, byte-preserving snapshots and the new title decoding/open guard. Probe exercised the changed SQL and helper in an isolated schema, not the full repository/app or actual browser. Added nine repository integration cases using the real library and backup API; hosted verification required. No gate changed. Local direct checkout still unavailable (DNS); no model inference or new language quality claimed.

No manual hosted matrix dispatch. The separate EuroLLM source-isolation candidate remains unchanged; latest exact experiment attempt never reached a runner. Continue actual-model evaluation when infrastructure permits.
