# 25 December 2026 — offline bundle wheel-copy integrity

Continuation of 9972ed5c34a6b73079507a7f0387658e3a99f352. Read release gates and continuation #8059908577; draft PR #2 head c7d4f84478a0a70a7ed22924048cf0a30544b9f7. Recovered archive 17728649153; nested SHA-256 ee019cb9723c613602d874abf0cc22070a06dda9f48338a08907cfda88cdf1cc. Exact parent production installer and existing test blobs independently matched 50301f2279fe9fdbdec8631d59deddc0b714189c and 2db6a261170f278bd21d204090ceeff63b7beaed.

## Reproduction and correction
The offline dependency ZIP builder hashed each wheel then copied it in a second pass without comparing the copied bytes. Same-size mutation and truncation between passes returned success with a stale manifest; removal already failed. The new implementation streams the wheel into its ZIP member in 1 MiB blocks, hashes those exact bytes, and rejects mismatch before writing the manifest. Existing exclusive output creation and cleanup remain. Source commit binding and offline install admission unchanged. No change to release requirements, wheel selection, application version, or native model access.

## Local verification
- Parent focused: 2 passed, 2 failed (same-size mutation and truncation returned success).
- Candidate focused: 4 passed in 1.36 s; mutations rejected, output cleaned, existing archive preserved, healthy ZIP CRC and SHA-256 manifest checked after extraction.
- Exact existing bundle tests, selected: 15 passed in 9.78 s, 6 deselected; actual offline pip install of a miniature owned wheel and import, extraction, tamper, dependency admission and existing environment controls. GNU time elapsed 13.11 s, max RSS 130376 KiB for selected pytest command (not total whole-machine RSS or full dependency installation).
- Combined suite attempt timed out after 17 progress dots; remaining six-test extras/cleanup selection timed out after four dots. No full-suite pass claimed. Actual full LinkScribe dependency installation and native speech still unverified in this environment.
- Tested candidate module blob e64b4e741fc89fa3178dc3580c819692a7b79e37; test blob fc49dac671922740a166f460f268b53c489eb40f.

## Remaining blockers
Direct git DNS still fails. Hosted job 159211952554 log retrieval still HTTP 404 BlobNotFound on this run. GitHub public status reports Actions operational. Native dependencies unavailable locally. No costly blind rerun, no complete latest tree reconstruction or full language/browser/resource qualification. The builder still assumes a trusted wheelhouse; digest agreement is not a signature or package safety check. Preserve cumulative history and draft until broader verification.
