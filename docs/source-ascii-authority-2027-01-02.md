# Explicit ASCII provider authority — 2027-01-02

Parent f0a4406194c78a74b8c38fb03b49f00e0802d8af, verified 236 commits ahead and zero behind feature head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Read V1-RELEASE-GATES.md and parent executable-identity evidence. Python lowercasing maps Kelvin sign to ASCII k, so a non-ASCII authority in the YouTube nocookie route was admitted despite the documented explicit allowlist. Check the original authority before case normalization, for both scheme-less and explicit links. ASCII case and root-dot aliases, Greek query metadata, all existing provider routes, and access restrictions remain unchanged. This is a conservative input policy correction, not evidence of an access bypass: the prior parser already dispatched only reconstructed canonical provider URLs. Unicode IDNA-equivalent spellings are now deliberately rejected.

## Verification
Recovered source archive 149986a; reconstructed parent sources.py blob ef2331d65c6605f4e151da9bc6bd6a2bd9bd6714 exactly. Parent focused tests 9/15 passed (six incorrectly admitted spellings), candidate 15/15. Combined 73/73 passed in 0.49s, wall 3.05s, peak RSS 107792 KiB, exit 0.
Command: PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 /usr/bin/time -v python -m pytest -q tests/test_source_ascii_authority.py tests/test_source_input_normalization.py tests/test_source_path_slashes.py tests/test_source_single_link_whitespace.py
Three unchanged test blobs matched the parent: 0bca04a36a282161e407e3b55da0c5cdb347ff9c, 0771a197b1cc8801da580fdacc2b439fee809bd9, f3f8a63f7b9b0b80bfec7ec615181cf481387001.
Candidate source blob 9663ff337993394b196b22fbd0b0fa734921ae16, test blob b6317a1431333e7da064799aba8f84bb2940927b.

## Open blockers
Direct Git ls-remote still failed DNS resolution. Native av, faster_whisper, ctranslate2 and yt_dlp absent. Rechecked four feature-head hosted push runs; all failed, no artifacts; Ubuntu job 159211952554 log retrieval HTTP 404 BlobNotFound at 2027-01-02T08:22:18Z. No repeat hosted runs dispatched. Parser tests do not verify acquisition, native transcription, browser, full integration, or bilingual semantic quality. No release criteria weakened or closed. Version unchanged. Publish on a separate cumulative branch; preserve PR #2 and feature/stable refs.
