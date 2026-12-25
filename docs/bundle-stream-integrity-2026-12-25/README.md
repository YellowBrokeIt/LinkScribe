# Streamed offline bundle integrity — 25 December 2026

Parent: 588e40f7d31887b101822fac71b349c8965ea374; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read exact release gates and continuation #8073414380. Source archive artifact 17728649153 verified outer SHA256 25a690b37fc0d68bcd4a869645a1e4ed585d7e182344666dec5aa866ed8247a4 and inner ZIP ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc (manifest match). Reconstructed exact cumulative packaging module d0d94e653328e78eb90f115b13261d7aa2ddb1e9; maintained fixture test_linux_bundle.py 2db6a261170f278bd21d204090ceeff63b7beaed verified against GitHub.

## Defect and correction

A streamed ZIP member could contain a corrupt data descriptor (signature, CRC or sizes) while valid central-directory metadata made it appear intact. The checked extractor now compares descriptors to admitted central metadata, supports signatureless/ZIP64 descriptors, and bounds the descriptor read by the next local header or central directory. BZIP2 members could also hide 4 MiB beyond the admitted CRC-valid prefix when local and central sizes agreed. Bounded raw BZIP2 streaming now verifies the complete stream, declared lengths and CRC. Existing STORED/DEFLATE handling remains, and LZMA continues to use the standard ZIP reader rather than strict raw termination verification.

## Verification

Exact parent: 9 passed, 18 failed (2.50 s). Candidate: all 27 new real ZIP cases passed (2.41 s), including normal and ZIP64 streaming in four codecs, signatureless descriptor, 16 corrupt descriptors and two matching-header hidden BZIP2 outputs. Ten existing extraction/inventory controls passed (0.95 s); separately, actual miniature-wheel offline installation, import and existing-environment preservation passed (5.64 s). The broader original package test command timed out after 120 seconds (16 displayed successful cases, not counted as a complete result). No fresh whole application or whole-machine resource verification.

Tested production blob ace48cf3df25b9912f2de0881f037fd2a42d3d10; test blob e4840fed1cd581edc197a4a7a5a78bd62b875535. Native faster_whisper, ctranslate2, av, yt_dlp and youtube_transcript_api absent; direct Git DNS failed and pip could not retrieve an admitted av version. Qualification job 160112353523 still HTTP 404 BlobNotFound at 19:22 UTC; run 51791080374 has zero artifacts. No additional hosted run dispatched. No new native inference or release gate closure; no version, model, or acceptance threshold change. Cumulative native qualification remains the priority.
