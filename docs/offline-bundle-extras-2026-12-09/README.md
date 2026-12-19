# Offline bundle dependency extras — 9 December 2026

Exact parent: f1ad2bc207dc02e090eda2eaa7721f143bf5f17c, draft PR #2. Version stays 0.3.0.

The Linux offline installer previously installed every wheel with --no-deps,
then checked root requirements with --no-deps and ran pip check. That sequence
silently accepted missing requested extras and transitive extras: pip check
does not validate extras. The real root requirements include yt-dlp[default].
A checksum-valid wheelhouse therefore could be declared installed while missing
dependencies required by that declared extra.

The candidate still installs only supplied wheels. It then runs the actual pip
resolver in dry-run/no-index mode against the installed set, without any wheel
search location. Direct references in wheel dependency metadata and direct
references/options in root requirements are rejected before creating the new
environment. Ordinary named requirements, conditional markers, requested and
unrequested extras retain their intended behavior. This is a conservative
local-only format for this project's generated bundle, not a sandbox for
untrusted executable wheels. No existing environment or library is removed.

## Local verification

Linux Python 3.13.5, venv pip 25.1.1. Exact parent source blob
85def2fdcedce6ade67e20a59feb33e27deda95e and prior test blob
c36f64a4637a39dc4f0b81d0f3c399899e338aab were checked with git hash-object.
New focused tests: parent 3/9 (17.84s); candidate combined suite 21/21
(23.67s), including all 12 prior tests and 9 new tests. The two missing-extra
cases actually reproduced success on the parent with real synthetic wheels,
real venvs and actual pip. Four local-only admission controls fail on the
parent before subprocess execution by design (not four demonstrated outbound
requests). Candidate rejects both missing-extra cases and removes only its
new environment; valid requested, unrequested and inactive-marker extras pass.
The four nonlocal controls verify rejection before a subprocess is started.
Existing fixture install, import, checksum, extraction and preservation tests
remain green. Tested source blob 2d7c38c6013b211ed69f80ed00efba243fd97d71;
tested test blob 2db6a261170f278bd21d204090ceeff63b7beaed.

## Infrastructure and release limits

Exact-parent PR platform run 48372863931 and push runs 48372848945 (platform),
48372848914 (browser), 48372848963 (candidate archive), 48372848911 (independent
QA) failed. Ubuntu job 148549548777 has null steps and actual log retrieval
returned HTTP 404 BlobNotFound; Windows and macOS also had null steps.
Direct Git DNS unavailable; faster_whisper, av, yt_dlp, ctranslate2 and
youtube_transcript_api missing locally. FFmpeg and pip available. No redundant
manual hosted run. This is an actual miniature offline wheel installation
regression, not an installed real LinkScribe dependency bundle, full app,
browser, inference, or complete resource qualification. Full real-wheel
offline installation and speech/language gates remain open. No release
criteria weakened or closed.
