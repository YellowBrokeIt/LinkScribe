# Bounded PCM spool — 2026-12-19

Parent and open draft PR #2: `3fe5fac7115ab5ef5b017506f6122b46c2a60aa1`.
Recovered exact candidate archive artifact 17328078390. Outer SHA-256
`45bcba36acb27a61482679bf571e367c5f38ce2dbd217cd9d7f1fb4bc2b539a2`,
inner SHA-256 `2c9347eb99c765b800bdb159af9de34802c08b896b716175d2a6e0eb5bfdeebe`;
manifest commit and both hashes verified before editing.

The prior bounded decoder retained all accepted int16 PCM in a BytesIO buffer
while allocating its full float32 waveform. At the existing two-hour limit
these payloads alone occupy 230,400,000 and 460,800,000 bytes. Keep short PCM
in an 8 MiB spool and roll it to a private temporary file before a larger
write. Allocate the exact final float32 array and read at most 1 MiB of PCM at
a time, using the original int16 conversion and in-place normalization. Close
on success, overflow or failure; reject short writes/reads and report local
storage errors without publishing partial audio. The sample cap, resampler,
FIFO grouping, recognition model/options, silence policy and timing remain
unchanged. No acceptance gate or version changed.

## Local verification

Python 3.13, Linux, actual NumPy and temporary files. Seven initial new controls
failed against the parent and passed after the repair. Final selected decoder,
ASR admission/timestamp retry/timing, live evidence observer and speaker plan
suite: 85 passed, 5 skipped (native PyAV/Faster Whisper unavailable). An earlier
broader ASR run: 103 passed, 39 failed, 4 skipped, with failures attributable to
missing Faster Whisper and PyAV. Not a full-suite pass. New tests include all
65,536 int16 values, actual rollover and cleanup, disk failure injection,
short read/write, small in-RAM inputs and pre-write rollover. Native long WAV
parity control is collected but locally skipped. Both speaker plan refreshes
validated using the existing source-binding tool; only app.py binding changed.

## Reproducible two-hour PCM measurement

`python docs/pcm-spool-memory-2026-12-19/benchmark.py /path/to/LinkScribe`
for each exact source version in a fresh Linux process. This executes the actual
app decoder, NumPy conversion and file spool with synthetic native-frame
boundaries. It does NOT run the actual PyAV decoder, Whisper, or whole system.
All six runs converted 115,200,000 samples to 460,800,000 float32 bytes with
identical SHA-256 `e98b326dd719b29f5cbca1fa97c0ac570c103c96a2106f6bbe84c8cfdfbacc6e`.

| Version | RSS KiB (three independent runs) | Decode seconds |
| --- | --- | --- |
| Parent | 804576, 791392, 791404 | 0.565954, 0.540205, 0.450168 |
| Candidate | 566568, 566560, 566588 | 0.620157, 0.196567, 0.477991 |

Median peak process RSS 772.86 -> 553.29 MiB (-28.41%, 219.57 MiB). Timing
varies; no speed claim. Candidate app SHA-256
`e560db8203b284da0be6c43a2292921b9b642865b9e36a352e962f3216257711`.
Tradeoff: up to 230.4 MB temporary local disk, possible filesystem cache RAM
and storage latency; this is not whole-machine or long-recording ASR approval.
Normal context-manager cleanup and simulated failure verified; native Windows
and macOS cleanup not yet verified. Narrow staging-only workflow requests real
PyAV/Faster Whisper frontend parity without downloading a speech model.

## Exact parent hosted evidence

Cross-platform push/PR, candidate ZIP installation, browser and fixed-text
speaker workflows passed. Independent QA 50534802008: Python 3.11/3.13 API,
fresh Linux install and real audio upload passed; language jobs failed.
Downloaded artifacts 17329560104, 17329680739, 17330215173 matched advertised
SHA-256 digests. Actual translation: 9 automatic passes, 2 review flags,
1 response-limit failure. Actual summaries: 5/6 structural; Greek quotation
case correctly rejected 865 characters against unchanged limit 644 and saved
original transcript/exports. Actual long Greek summary run measured peak
4236.1 MiB concurrent RSS / 4210.5 MiB PSS across 2304 samples on a 16 GB host,
not whole-machine qualification. Structural checks are not semantic approval.
No repeated language inference dispatched for this unrelated resource change.
