# Runtime executable identity during version admission — 2027-01-02

Parent 790747dd3ed407ba197a9489b2cd6157fbfbf0e4, verified 235 commits ahead and zero behind draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES.md and parent runtime-probe-closed-stdout evidence. Preserve the feature and stable branches.

## Reproduction and correction

A runtime executable that is replaced, rewritten or removed during its version probe could still be admitted using the old version output. Real local executable fixtures reproduced all six cases (Deno and Node), plus Deno incorrectly preempting a supported Node fallback. Compare lstat and stat metadata immediately before and after the probe: device, inode, mode, size, mtime and ctime, excluding access time. A disappeared path fails closed via the existing OSError handler. Preserve the prior timeout, output cap, security floors, canonical path dispatch and provider access policy. This is a conservative metadata check, not an atomic guarantee against replacement after the probe or adversarial manipulation of filesystem metadata. No extra binary reads or new runtime dependencies.

## Local verification

Parent runtime blob d84e3ac5192e54b180960cbb79f60dc44d522366 verified exactly. Parent new tests: 1/8 passed, 7 failed with incorrect version admission or fallback selection. Candidate new tests: 8/8. Combined candidate: 55/55 passed in 0.34s, wall 1.76s, peak RSS 104592 KiB, exit 0.
Command: PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /usr/bin/time -v python -m pytest -q tests/test_runtime_probe_identity.py tests/test_deno_version_admission.py tests/test_runtime_december_security.py tests/test_runtime_symlink_binding.py
Unchanged local test blobs match GitHub: 0d689dcf408fb9715c28d203c811a2d74eb6eb7d, 9803a4f7dcedef47fd93d2401589bcfb39b8f3f0, d2cdf3eb332f5a615ee845e52ce10b857bbf0480.
Tested new blobs: runtime a1cb6787d903155af5f51bcf2c74067a324a48cb, tests 90c47fc9f7337c05beea755794a7dad9ae5a75e4. These use actual Linux subprocesses, not real provider or model execution. RSS is test process only.

## Remaining limits

Direct Git ls-remote failed DNS resolution. Local av, faster_whisper, ctranslate2 and yt_dlp absent. Rechecked four exact feature-head push workflows: all failed. Fetching job 159155279324 logs returned HTTP404 BlobNotFound at 2027-01-02T07:14:40Z. No redundant hosted runs dispatched. Native Windows/macOS, full application integration, actual source acquisition, speech/semantic accuracy and whole-machine qualification not verified here. Separate cumulative review branch preserves the draft and stable refs; no release gates or version changed.
