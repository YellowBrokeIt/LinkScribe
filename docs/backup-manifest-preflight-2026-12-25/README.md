# Backup manifest preflight — 25 December 2026

Parent 6702d67b2533569421a965589b418304337327aa (21 ahead, zero behind draft c7d4f84); prior continuation #8047990231.

The restore path previously expanded the transcript member (up to 100 MiB) even for an impossible manifest version, format, record count or digest representation. Validate those fields before reading the payload. Reject negative counts before staging; previously rejected by the final count comparison. Retain the actual SHA-256 comparison, CRC, local/central header checks, archive and JSON caps, record staging, transaction and version compatibility. An admissible but incorrect digest still requires reading and checking the payload. Diagnostic precedence may differ for archives with multiple defects.

## Verification

Python 3.13.5 local pytest, exact extracted production restore entry function, strict JSON decoder, directory preflight and bounded ZIP reader. Source excerpt fingerprints matched the fetched immutable source. Parent 5 passed / 11 failed; candidate 16 passed. Ten malformed manifests reached the payload reader on parent; negative record count reached the staging sentinel. Four version 1/2 stored/DEFLATE combinations reached staging on both; syntactically valid incorrect digest rejected on both. Actual ZIPs and actual member reader, sentinel at the staging boundary; not a full database/API/browser restore. Test SHA-256 654293d03549d43a89c57547f17a242ecdc942762f9fd23647e09b74fd5dc0d8.

Separate isolated one-run probe: invalid format manifest plus a 32 MiB highly compressible synthetic transcript member, 32,954-byte archive. Prepared input before tracing. Parent peak Python allocation 37,916,814 bytes (0.1025 s), candidate 44,426 bytes (0.0007 s). Not whole-process RSS or valid restore throughput.

Direct Git DNS unavailable; AV/Faster Whisper/yt-dlp not installed locally. Actual Ubuntu job 159211952554 log retrieval returned BlobNotFound/404 again. Public status no incidents Dec 24; repository-specific recovery unverified. No redundant hosted retry. Full backup/restore API/browser, fresh native inference, provider access, semantic/speaker accuracy and whole-machine gates remain open. No acceptance gate weakened or closed; version 0.3.0.
