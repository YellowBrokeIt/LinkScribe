# Linux offline bundle member integrity — 25 December 2026

Exact cumulative parent 452fefa3e0ba974cb5b41841982e12b6cc1c3be6; draft PR #2 feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Version remains 0.3.0.

## Defect and correction

A real ZIP fixture containing a valid source or manifest prefix plus 4 MiB of
additional output was silently accepted when central-directory uncompressed
length and CRC were forged to describe the prefix. All four stdlib ZIP codecs
accepted the mismatched local/central headers. Even with both headers forged,
the old DEFLATE reader accepted extra expanded data, an incomplete compressed
stream and trailing compressed bytes. These are locally constructed corruption
controls, not evidence that a published package was corrupted.

The extractor now preflights local flags, codec, CRC and sizes against the
central inventory (including ZIP64 sizes for non-descriptor members), verifies
STORED length agreement, and streams DEFLATE data to the declared byte limit
plus one diagnostic byte with explicit end-of-stream, trailing-byte and CRC
checks. It opens the archive only once and keeps the existing manifest cap,
disk-space check, exact inventory, SHA-256 verification, exclusive destination
creation and failure cleanup. No extra full-file checksum pass. Existing valid
STORED, DEFLATE, BZIP2 and LZMA repacks and ZIP64 streaming descriptors pass.
BZIP2/LZMA still use the standard ZIP reader after header checks; this change
does not claim strict raw-stream bounds for those alternate codecs or verify
data-descriptor contents. The supported generated package uses STORED.
Checksums remain corruption detection, not authenticity.

## Verification

Recovered archive artifact 17728649153; inner source ZIP SHA-256
ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc matches
manifest (archive commit 4fd493d84dce8eeb241f908f851e5e0c1633604e).
Reconstructed distribution/linux_bundle.py from exact compare patch; parent
blob 5ce5525d89c7546c249e2b1b0cc2e94b1f3ce42b. Three maintained package
test files matched Git blob hashes 2db6a261170f278bd21d204090ceeff63b7beaed,
fc49dac671922740a166f460f268b53c489eb40f and
4c53c1e68847fc024365cc87e929bcca0e357109. Release gate document matched
939a41ba141f53b354abf9daa5e8012d5be1564b.

Linux CPython 3.13.5. Initial expanded controls: parent 6/18 (12 failed),
candidate 18/18. Added a complete actual checked extract, local miniature
wheel install and executable import control (including builder ZIP64).
Final tests partitioned to avoid execution timeout; all 49 passed:
- test_linux_bundle_member_integrity.py + test_linux_bundle_build_integrity.py:
  23 passed, 7.22 s wall, 200908 KiB max process RSS.
- test_linux_bundle_missing_extra.py: 5 passed, 16.73 s wall, 129848 KiB.
- test_linux_bundle.py: 21 passed, 24.34 s wall, 130356 KiB.

A 9,142-byte DEFLATE archive with matching forged headers and hidden
4 MiB manifest output was accepted by the parent with 9,867,189 bytes
peak traced Python allocation; the candidate rejected it with 74,297
bytes peak traced allocation and no destination. This is a focused
tracemalloc observation, not whole-machine or native speech resource fit.
Exact tested source blob d0d94e653328e78eb90f115b13261d7aa2ddb1e9 and
test blob 94e747513d533b684fd12c61e76851f89280b987.

## Remaining verification

Retried GitHub qualification job 160112353523 log retrieval: HTTP 404
BlobNotFound. Checked 600 recent artifact records (December 16–24);
no offline package, wheelhouse or portable speech cache found. Direct
Git DNS unavailable; local av, faster_whisper, yt_dlp and ctranslate2
absent. Attempted approved public PyAV wheel retrieval through available
web/download route; binary download unavailable. No provider access
restriction bypass and no redundant hosted retry. The full actual
dependency bundle and real model inference were not exercised here.
Other production modules and maintained tests remain at the cumulative
parent in Git, not all reconstructed locally. Fresh model quality, live
provider access, timing, complete cumulative execution, and whole-machine
resource fit remain open. No acceptance gate weakened or closed.

Reproduce on an exact candidate checkout with system FFmpeg:
    pytest -q tests/test_linux_bundle_member_integrity.py tests/test_linux_bundle_build_integrity.py
    pytest -q tests/test_linux_bundle_missing_extra.py
    pytest -q tests/test_linux_bundle.py

Continue with native execution and cumulative qualification when accessible,
not by treating this miniature-wheel check as full LinkScribe installation.
