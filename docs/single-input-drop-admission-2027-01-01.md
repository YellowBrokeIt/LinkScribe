# Single-input drop admission — 2027-01-01

Parent 49a2c31d4de21037c9c755ec73ed9b9566733f09 (review/launcher-child-ready-race-2027-01-01); feature branch/draft PR #2 at c7d4f84478a0a70a7ed22924048cf0a30544b9f7, 209 ahead / zero behind. Reviewed release gates and newest preceding evidence. Recovered exact static/index.html from retained runtime overlay, verified Git blob c310b5a4375ef9558af631c47b7c13a8c39906ae before modification.

## Reproduction and correction

A drop of two media files assigned both to the nominally single-file HTML input in actual Chromium; the submission handler selected only files[0]. A multi-line drop on the single-link input also silently retained only the first line. A text/uri-list beginning with a comment selected the comment instead of its actual URL. Reject multiple-file drops while preserving the previous selection and explicitly explaining the one-file workflow; independently guard submission from an already populated multi-file input before any request. Preserve the previous URL on ambiguous multi-link drops and point to the existing Batch links tab. Ignore URI-list comments and blank lines, but not plain-text comment syntax. Clear local feedback when a valid replacement is selected or the field is edited. This does not implement batch file uploads or change provider rules, server input contracts, access restrictions, consent or model settings.

## Verification

Actual Chromium 144.0.7559.96 on Linux, Playwright real DOM and synthetic DataTransfer events. Same five regression cases on exact parent: 0/5 (five failures in 6.86s), including actual FileList containing second.wav/third.wav and attempted XMLHttpRequest construction. Candidate: 5/5 in 6.84s, measured command 9.42s elapsed; Python test-process peak RSS 140192 KiB (not whole browser or machine). Tests cover two media files, single replacement, a direct multi-file input with no request, two URI-list/plain-text multi-link drops, and a URI-list comment with valid URL. The transport guard test replaces XMLHttpRequest to detect attempts; no actual media transfer or ASR claimed. No page errors in passing tests. Reproduce: LINKSCRIBE_BROWSER_EXECUTABLE=/usr/bin/chromium python -m pytest -q tests/test_single_input_drop_browser.py --tb=short.

Locally tested production blob f11a08645e97caec3a8ff749217d0e63147c1e9b and test blob 34c39d78b20f6fbd73c7527e8f23bad5d0edc42f matched created Git blobs exactly.

## Limitations and next work

Direct repository clone remains unavailable (DNS failure). Explicit public PyPI index download of faster-whisper==1.2.1 returned no matching distribution (no available versions); the public package listing exists. No fresh native speech/translation or complete dependency-bundle verification. Exact feature job 159155250522 log request again returned HTTP404 BlobNotFound at 08:17:57 UTC, not an actual execution diagnosis. No redundant hosted job dispatched for the browser-only patch. Cumulative isolated review checkpoint, not a feature-branch or PR integration. No gate changed or closed; version 0.3.0 remains.
