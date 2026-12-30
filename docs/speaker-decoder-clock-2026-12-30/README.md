# Speaker decoder sample clock and setup diagnostics — 2026-12-30

Parent: `1a6d0dc5c5bd56d3ff4330715eba96ceeeecacec`. Draft PR #2 feature head: `c7d4f84478a0a70a7ed22924048cf0a30544b9f7`. Version 0.3.0 unchanged.

## Change and scope

The ordinary recognition decoder clears demuxed frame PTS before resampling (app.py at the same parent). The public optional speaker decoder did not. This makes its resampling contract inconsistent with the contiguous decoded-sample clock used for recognition and speaker attribution. Clear PTS before resampling here as well. This is a conservative parity correction, not acoustic validation of real media with discontinuous timestamps. No change to format, sample limit, flush, model, cluster criteria or source text.

Also distinguish a missing or incomplete PyAV installation (missing/noncallable open or resampler, invalid time base) from a damaged audio file. A negative time base previously bypassed the container duration check. The decoded sample cap, valid container duration check, no-stream, empty and nonfinite-sample rejections remain intact.

## Local verification

Executed Python pytest on the exact extracted production decode_mono function with its real imports, SAMPLE_RATE and DiarizationError. No historical surrounding application was treated as current. The isolated parent blob hash was 7524bd7223473599d988a7a76043b5ab14013c6a; candidate 5ec941059fe74d06862577f7e77f75e944ee1a25; both were independently reconstructed from the fetched full production blob and matched. Full source parent blob ecff2e5cb6ac6eef1739418e52da311e60d9868f; full replacement blob 9a6c862c904bf56688a13776c953524735ab530a. Test blob 6a87bcdafbb6811134f8b188ed67ab4d14f70680 matches the executed file.

* Parent: 6 passed, 12 failed (0.32 s).
* Candidate: 18 passed (0.08 s).
* Real NumPy float32 arrays and Python array buffers; controlled PyAV container and resampler, not native media decoding. Sample order, values, resampler flush and all five existing media guards verified.
* Parent fails three timestamp fixtures with a controlled strict resampler, missing-package/API controls and invalid time-base controls. The strict resampler is a simulated contract, not evidence that native PyAV failed on those actual recordings.
* Actual environment: av, faster_whisper, yt_dlp imports failed with ModuleNotFoundError. SpeechBrain encoder and torchaudio imported successfully. Offline pip installation failed with no matching av distribution. Direct Git remote DNS resolution failed. Fresh Linux installation job 159155250232 on feature run 51499765900 returned HTTP404 BlobNotFound on log retrieval. Candidate archive run 51499765877 had no artifacts. Four feature push workflows report failure; real upload and language jobs skipped.
* No full app, native speech, browser, acoustic accuracy or new hosted qualification claimed. No hosted rerun dispatched for this isolated change, and no gate weakened or closed.

Continue from this commit or a verified newer descendant. Priority: recover exact full runtime, actual decoder and speech evaluation, then fresh semantic and resource qualification. Do not equate this correction with successful native transcription.
