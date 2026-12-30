# Offline install interruption recovery — 2026-12-30

Baseline: d4d64e1985487d4f9d1aef06cabec323673b361e, cumulative review branch; draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES and preceding startup-lock evidence before choosing this work.

## Reproduction and correction

A real Linux parent-only SIGKILL during controlled pip subprocess activity released the old startup lock while the child remained alive. A partially created interpreter was visible. A pending malformed marker also reached the launcher's probe. Initial five regression cases: 3 passed, 2 failed on baseline. This is a separate failure from simultaneous normal startup.

The installer now passes the existing lock descriptor to each immediate venv/pip child; records an installation marker bound to the directory device/inode before starting venv creation; removes it only after successful pip check; and preserves a positively identified interrupted environment by moving it to a unique .linkscribe-interrupted-*/.venv before a new retry. Unrecognized existing environments are never moved. Launcher admission rejects pending markers under the same startup lock. No dependency, model, provider or version changes.

## Local verification

Final seven cases: 7 passed in 19.99 s; measured command elapsed 25.98 s and peak RSS 129212 KiB. Actual Python venv and miniature local wheel installation, actual SIGKILL, controlled subprocess pause, real pip retry and imported module output 42; interrupted contents and user data preserved. Also verified malformed/missing/symlink markers, symlink environment preservation and marker-free launcher delegation. Test blob expected 7b44b5a9229314d007050167e720f78adc2797b3.

Scope: verified historical source archive artifact 17728649153 (inner SHA256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc), exact current installer/verification and launcher admission functions recovered and checked by length and independent FNV-1a fingerprints before testing, modified function fingerprints verified before publishing against the full current source. Other local functions were historical; marker-free delegation uses a stub, not a running full app. No full current-tree or native speech verification. The interruption case controls timing with a wrapper; inherited lock protection covers immediate children, not arbitrary independently detached descendants. The pre-marker crash window may require manual recovery of an unrecognized directory; no power-loss durability claim. Retained interrupted environments require disk space and are not deleted automatically.

## Remaining release work

Latest hosted log lookup for job 160112353523 returned HTTP404 BlobNotFound; direct git DNS failure persists. Native PyAV, faster_whisper and yt_dlp unavailable in local environment. Real historical translation artifact 17729128077 has ten automatic passes/two reviews, not semantic acceptance (tense errors remain). Full native recognition and translation, provider paths, integrated browser, packaged installation and measured application resource gates remain open. No gate weakened or closed; version remains 0.3.0.
