# Grouped Greek final synthesis experiment — 13 December 2026

## Actual failure

Development base: `e54dc35fe7a4626558e30891fb515e7051b3df2d`. Draft PR #2 remains on the
development branch. The previous indexed experiment at a9fa374 failed in
[run 49081359331](https://github.com/YellowBrokeIt/LinkScribe/actions/runs/49081359331).
Downloaded artifact 16662412651 matches ZIP SHA-256
`3fcbe7d17e89d2097dfa99cb9022e28ba26ed9d15e6b639b65cfa81710ddfaaf`.
The original timeout ledger is artifact 16658668166, SHA-256
`a5cf6bc69f1d020b5ebc56b4840d36d84b2e5d2b0d3910c375a5c9fbb9817d6a`.
The source archive 16658565160 binds the exact development commit; its inner
archive SHA-256 is c31d594b33a412a82069ba07ebea9ec59379b842022e94da184e2f96676c5f9a.

The fresh final response completed in 146.505 seconds, 135 generated tokens,
but produced just one ungrammatical and incomplete sentence and referenced
nonexistent sentences 2–10. The application correctly rejected the result.
The actual final unload acknowledgement arrived in 0.002 seconds. Ollama
0.40.12 / qwen3:4b digest
359d7dd4bcdab3d86b87d73ac27966f4dbb9f5efdfcc75d34a8764a09474fae7.
No semantic pass.

## Isolated alternative

The default-off LINKSCRIBE_EXPERIMENT_GREEK_GROUPED_SYNTHESIS experiment
applies only to the compact Greek final stage. It replaces cross-array integer
references with two ordered groups of complete sentences: 2–4 overview
sentences and 1–4 additional points. The application builds the public summary
from the first group and key points from both, so each fact is written once
and references cannot point outside the generated text. Duplicate, incomplete,
overlong or malformed facts are rejected; the original compact 420/160
character bounds, eight-point cap, source chain, deadline, model, input
budget, chapter starts and script guard remain. The projected key points
intentionally include the overview facts; this is a trial presentation
choice, not a change to the default. It cannot repair lost earlier facts,
guarantee Greek grammar or establish meaning.

## Local verification

Exact source recovered from archive; enhancements.py parent blob
a5000ef3c09387ce41a06b8ae2fbe2a6da22787a confirmed against GitHub.
Python 3.13.5:

    PYTHONPATH=.:tests python -m pytest -q tests/test_greek_grouped_final.py tests/test_greek*summary*.py tests/test_summary*.py --disable-warnings

403 passed, 12 subtests passed; 18 new focused tests included. Initial direct
pytest collection failed for missing import path; corrected invocation used
PYTHONPATH. One new duplicate test initially used a different accent pattern
rather than the same casefolded text; corrected the test, not the validator.
This does not claim accent-insensitive or semantic duplicate detection.

    PYTHONPATH=.:tests python docs/greek-grouped-final-2026-12-13/probe.py --artifact /mnt/data/linkscr-parent.zip --failed-artifact /mnt/data/indexed-native.zip --output /tmp/ls-grouped-replay.json

The probe passed: original timeout reproduced with 32/32 exact events;
actual previous malformed response rejected; candidate retained prefix 30/30,
same final input/options/deadline, eight structural checks with an explicitly
synthetic final response. The adapted view is only used for independent
legacy chain/prose checks, not represented as a native ledger. No native
inference locally (Ollama not installed). No fresh whole application test
or release gate closure.

Local Git blobs:
- enhancements.py c5b7a98705a67828e608e1be470093f402ca92a4
- tests/test_greek_grouped_final.py 622ee543c2911fd611fea766801fc336751c8a61
- probe.py 2b8f5d11c83b5d36db8f86aa5a8a639f46b37289

A path-scoped hosted experiment is provided to execute just the changed
final request and verify a fresh unload after the exact replayed prefix,
using the same pinned runtime and model. Review the actual output against
the source, not just the structural checks, before any promotion. No
version or acceptance gate change. Version remains 0.3.0.
