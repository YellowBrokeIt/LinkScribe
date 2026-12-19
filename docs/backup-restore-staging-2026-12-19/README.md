# Backup restore memory and atomicity checkpoint — 2026-12-19

## Verified baseline

Feature branch and draft PR #2 were read at fac62d9138123303db9e113718c0263970f1dcf6. Release gates and prior continuation were reviewed. Recovered exact source from candidate artifact 17320229424 (outer SHA-256 301acf56a9861f50c1173c36a5e70458b51db925b7c9dd7ca4a72645ac12e8eb; inner archive 18314ea3a77cbcec0d4f123fed7d7bd045b1a503a7c01d704d84de9b293b0428). Parent library_backup.py Git blob 6e82e6bc5052f1e0808b1e44c44473a7cf6b6fc9.

Exact-parent hosted platform, candidate installation, browser and fixed-text speaker pipeline runs passed (50516335655, 50516328652, 50516328663, 50516328634, 50516328630). Independent QA 50516328633 failed despite passing API Python 3.11/3.13, fresh Linux and actual speech upload. Actual downloaded artifact digests matched GitHub:
- Translation 17321558757: 3ee18285995b6ebbd4706f1d23060c50d1e586b3a0ad7b7b08029a516b844e9f. Twelve completed, eight automatic passes, four review; no errors. Semantic review still finds wrong meanings and names.
- Short summaries 17320669970: b463266c5ebec9064f2a61e8f1cfca84259d95aa37957ab935488e0bca33adbb.
- Long summary 17322822212: 098a7a762937643c1e84046be9fb94be5e74b048b61c5693a889b97c58649c1e.

Combined summaries four of six structurally passed. Greek quotation direct result exceeded 644 characters (865); long Greek rejected presentation-specific permission misrepresented as unrestricted, retaining transcript. Long Greek peak combined RSS 4236.2 MiB / PSS 4210.7 MiB, 4884 samples, wrapper elapsed 1731.347 s. Process budget passed but not whole-machine qualification. No repeat of this expensive language test requested for an unrelated restore fix.

## Implemented

Previous restore decoded the full JSON tree and kept a list of serialized SQL parameters; large valid backups could inflate process memory. Now the strict JSON decoder reads top-level fields and records one at a time, stages validated parameter arrays in a private temporary file, and checks count and SHA-256 integrity while inserting inside a single SQLite transaction. Invalid input is rejected before connecting to the library; staged read/write failures roll back or avoid the transaction. Existing limits (50 MB ZIP, 100 MB JSON, 200000 records), checksum/ZIP checks, duplicate IDs and duplicate keys/nonfinite numbers, v1/v2 and existing-ID non-overwrite are preserved. No new dependency. Full decoded payload and largest record still reside in memory; temporary disk/cache is a tradeoff, not full streaming decompression. No whole-machine qualification claimed.

## Actual local verification

Linux x86_64, Python 3.13.5. New 38 focused tests include v1/v2 and all eight legacy encodings, field order, malformed/late data, local edit retention, temporary I/O failures, corruption and real SQLite trigger rollback. Full selected command:
    
    python -m pytest -q tests/test_restore_staging.py tests/test_backup* tests/test_streamed_backup.py tests/test_restore_upload_stream.py tests/test_library* tests/test_batch* tests/test_refresh_speaker_plan.py

1422 passed, 11 skipped in 28.88 seconds. New native/full suite not run locally; faster-whisper and yt-dlp were unavailable. Both frozen speaker plans regenerated and independently validated; only library_backup.py source digest changed. No acceptance gate or test threshold modified.

Actual same-archive fresh-process SQLite restore benchmark, 60000 synthetic bilingual transcript records with translations, summaries and chapters. The retained measurement script is the exact executed script (historical /tmp/lswork paths; adapt to a disposable checkout and temporary directory if reproducing, never a live database). Prepare, parent and candidate are separate invocations. Save the original parent module to the script's parent_library_backup.py path. ZIP digest includes timestamps and may differ on regeneration; payload is deterministic.

Payload bytes 48266733, ZIP bytes 819991. Payload SHA-256 e00357b7114678d10dd9ff4631ad702c028867b2b0deba5ceaca1ee43a2f7557; archive SHA-256 cd4dd6674d3c87114fc52f66f0478a42045207e12ba6fd0d07fc501bbb01dbb7.

| Measurement | Parent | Candidate |
|---|---:|---:|
| Initial process max RSS (KiB) | 96440 | 96400 |
| Peak process RSS through restore (KiB) | 402872 | 230672 |
| Restore seconds | 2.871 | 3.398 |
| Imported / total | 60000 / 60000 | 60000 / 60000 |
| SQLite integrity_check | ok | ok |
| Database bytes | 71086080 | 71086080 |

42.74% reduction in peak process RSS for this fixture; 0.527 seconds slower. Full ordered row digest identical: f590261aade82baf04a86581cba306d2648fe31779a1fdfa4e93ded4d371fcc0. RSS measured using Linux ru_maxrss immediately after restore; it is not host memory or disk cache. Disk-full behavior tested with injected I/O errors, not physically filling the disk.

Stage separately for review, preserving the verified feature/PR head and avoiding a redundant expensive native language run. Next integrate after exact-head reconciliation; further provider coverage, Greek/English semantics and whole-machine resource qualification remain unresolved. Version remains 0.3.0; do not release.
