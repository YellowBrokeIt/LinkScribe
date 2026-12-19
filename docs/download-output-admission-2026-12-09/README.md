# Continuation: downloaded-media output admission (2026-12-09)

Parent: `6a16986fc11e2fa59c0fda928637ed14a9f6321d`. Draft PR #2. Release gates unchanged, version 0.3.0.

## Defect and decision

The downloader uses non-overwriting mode, but previously selected the largest accepted-suffix output after a download attempt. A stale file could therefore be returned as a new recording when the provider skipped writing it. A linked directory or linked output could redirect writes or reads outside the job directory. Empty and ambiguous outputs were accepted. This checkpoint refuses pre-existing audio-prefixed entries before provider access, rejects a linked/reparse/non-directory job directory, and requires one non-empty regular media output within the existing byte limit. Unrelated transcript exports are not touched by this function. Existing provider metadata validation and restrictions remain in place. A multiple-output result is now an explicit failure, not a guessed selection.

## Actual verification

Executed the exact extracted production function, using a local minimal app/source shim with matching constants, a simulated yt-dlp extractor and real temporary files on Linux. No actual provider, full app import, or ASR run. The test file is intended for ordinary pytest collection with the real app and source parser.

- Parent: 10 failed, 3 passed in 0.10s.
- Candidate: 13 passed in 0.04s.
- Failures included skipped download returning a previous recording, pre-existing files/parts, linked directory/file, empty and multiple outputs. The directory output was already rejected by the parent but without the specific diagnostic. No-output, size-limit and normal-output-with-export controls passed both.
- SHA-256 of extracted parent function (one trailing newline): b6fb53f04bc7c7f6e56cc96eac83f72a82a22d9f17e96a603dcce0d4f09ad866
- SHA-256 of extracted candidate function: 485d5d97e6a858f1a88e87acf75c469f71de9df64fedbbe4eac424d5c52e01dc
- SHA-256 of test file: 51d30a23baecb4d4553ed9a8eb29802857c74962a67bf7e500eba487ddab6636
- Extracted parent/candidate Git blob hashes verified against locally calculated hashes: ab8e0d0becfc61a02bcf98cbc9e1cf300f551904 / 4ed563fabf254ccdb7d619959438ff821e0f2d16.

## Limits and next verification

All five parent push workflows failed. Platform run 48194665602 has null step lists; Ubuntu job 147931185500 log retrieval returned HTTP 404 BlobNotFound. No execution traceback available. Local Git DNS remains unavailable; PyAV, faster-whisper, yt-dlp are absent. No redundant manual hosted rerun. Full application, actual extractor behavior (including any legitimate multiple-output cases), concurrent filesystem replacement, ancestor links, hardlinks, Windows reparse handling, bounded decoding, language quality, and release gates are not verified here. This change is not a complete filesystem security boundary. Existing cleanup outside this function is unchanged. No release criteria weakened or closed.
