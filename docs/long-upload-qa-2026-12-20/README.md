# Two-hour native upload: isolated resource verification, 2026-12-20

Base: 4292107964e5327707ccbfa0a7491f063f792c2b. Draft PR #2 stays unchanged during this trial.

## Why this checkpoint

The release gates still require measured long-recording behavior and modest-machine fit. Earlier successful short real uploads and two-hour PCM buffer tests do not establish two-hour native speech recognition. The new opt-in workflow runs the existing default Small CPU ASR through the actual multipart API under a Linux cgroup memory.max of 7838314496 bytes (7.3 GiB rounded down to 4 KiB) and memory.swap.max=0. It records kernel memory.peak, memory.events, worker process high-water RSS (6 GiB limit), CPU user/system time, affinity, host RAM and swap samples. It refuses to certify absent limits or increased max/OOM counters. This is a workload bound, not a whole-machine RAM qualification.

The generated English speech FLAC has 24 predetermined marker windows over 12 ten-minute blocks, including the final seconds, and repeated spoken filler. The reference stays outside recognition. The worker verifies chronology, all timed marker windows, saved SQLite record, source input cleanup and five exports. A separate interpreter verifies restart durability and exact exported contents (ZIP members rather than timestamped headers). The hosted run downloads the already-pinned public recognizer, verifies its revision, size and hashes, then runs offline. No production code, provider policy, version or release criteria changed.

## Local evidence

Recovered and checked candidate source archive from artifact 17335477457 (SHA-256 87be163faf975ce12c11b0eb2ba977836bd701bb5b4c78f0170360a7ccaec7aa; inner source ZIP 77e4a8ec3c73cb1f801428aef681555d1839c72d36b1ecad6ab06a58c9ae00ff).

Final focused + related ASR admission, bounded decoding and upload spool suite: 44 passed, 5 skipped. Python compilation, workflow YAML parsing and bash syntax checks passed. Full local fixture generated twice, same SHA-256 4ef0f4ee8b44f24f5f5ebb46488614115fb37d53027888a702a6c4ba568fa9ee, 111214299 bytes, 7200 seconds, 16000 Hz mono. First marker at 3 s, last at 7188 s. The actual 111 MB multipart upload, SQLite persistence, five exports and fresh interpreter restart passed a controlled recognition-boundary simulation with 24 supplied marker segments. This is not a native recognition result. Local PyAV, faster-whisper and yt-dlp were unavailable; real native qualification remains pending. Generated repetitive speech is a development stress fixture, not natural-language accuracy evaluation.

## Latest Greek native recovery and other outstanding gates

Native run 50575556671 (job 156057025137) on review checkpoint d39986002168f547b4a31cf6ea8012cdba685cb1 completed a single inference in 85.053 s, 375 generated tokens, retained all four entries and verified source unchanged and unloading. Downloaded artifact 17345302703 SHA-256 c77baf514209def927a2e5b968d90756d44eb2ed3e2fcc52d45411c70b9cd78b matches the log. The count was no longer translated as speaking; however "μετρήκε" is nonstandard, "She wrote" becomes present-tense "Γράφει", and group/consent/never wording remains inaccurate. No semantic approval or promotion of that review branch. Do not endlessly repeat this narrow prompt experiment.

Feature live-source run 50552832866 confirms Dailymotion and silence/noise controls but five individual YouTube/Vimeo fixtures failed. No access bypass. Broader provider support, faithful bilingual output, actual two-hour inference and whole-machine resource qualification remain unresolved.

The isolated workflow is deliberately limited to this review branch family, rather than rerunning costly full model jobs. Inspect raw native artifacts before making any acceptance decision.
